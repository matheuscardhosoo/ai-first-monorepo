#!/usr/bin/env python3
"""
Multi-Agent Execution Plan File Lock Auditor.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Enforces:
- File Lock Collision Gate: Active in_progress execution plans (docs/plans/*.md) must not lock overlapping files.
"""

import os
import glob
import sys
from typing import Dict

# Ensure script can locate base validator
current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(os.path.dirname(current_dir))
common_dir = os.path.join(repo_root, "packages", "common")
if common_dir not in sys.path:
    sys.path.insert(0, common_dir)
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from agentic_validator import BaseAgenticValidator

try:
    import yaml  # type: ignore
except ImportError:
    yaml = None


class LockValidator(BaseAgenticValidator):
    rule_name: str = "Multi-agent file lock collision"
    validator_name: str = "check_locks"

    def execute_validation(self):
        plans_dir = os.path.join(self.repo_root, "docs", "plans")
        if not os.path.exists(plans_dir):
            self.metadata["active_locks"] = 0
            return

        plan_files = glob.glob(os.path.join(plans_dir, "*.md"))
        active_locks: Dict[str, str] = {}  # file_path -> plan_file

        for p in plan_files:
            rel_p = os.path.relpath(p, self.repo_root).replace(os.sep, "/")
            self.checked_count += 1

            try:
                with open(p, "r", encoding="utf-8") as f:
                    content = f.read()

                if "---" not in content:
                    continue

                parts = content.split("---", 2)
                raw_frontmatter = parts[1]

                data = {}
                if yaml:
                    data = yaml.safe_load(raw_frontmatter) or {}
                else:
                    # Fallback simple line parser
                    for line in raw_frontmatter.splitlines():
                        if ":" in line:
                            k, v = line.split(":", 1)
                            data[k.strip()] = v.strip().strip("\"'")

                if data.get("status") == "in_progress":
                    locked_files = data.get("locked_files", [])
                    if isinstance(locked_files, list):
                        for item in locked_files:
                            path = item.get("path") if isinstance(item, dict) else item
                            if not path or not isinstance(path, str):
                                continue

                            clean_path = path.strip().strip("\"'").replace(os.sep, "/")
                            if clean_path in active_locks:
                                other_plan = active_locks[clean_path]
                                self.add_violation(
                                    file=clean_path,
                                    rule="Multi-Agent Concurrency Invariant",
                                    message=f"Collision: file is locked by both '{other_plan}' and '{rel_p}'",
                                    fix=f"File '{clean_path}' is already locked by active plan '{other_plan}'. Wait for plan completion or release lock before modifying.",
                                )
                            else:
                                active_locks[clean_path] = rel_p
            except Exception:
                pass

        self.metadata["active_locks_count"] = len(active_locks)
        self.metadata["active_locks"] = sorted(list(active_locks.keys()))


if __name__ == "__main__":
    sys.exit(LockValidator.main())
