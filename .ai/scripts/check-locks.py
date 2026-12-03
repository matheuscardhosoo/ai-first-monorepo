#!/usr/bin/env python3
"""
Multi-Agent Execution Plan File Lock Auditor.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Enforces:
- File Lock Collision Gate: Active in_progress execution plans (docs/plans/*.md) must not lock overlapping files.
"""

import os
import glob
import re
import sys
from typing import Dict, List, Union

# Ensure script can locate base validator
current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(os.path.dirname(current_dir))
common_dir = os.path.join(repo_root, "packages", "common")
if common_dir not in sys.path:
    sys.path.insert(0, common_dir)
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from agentic_validator import BaseAgenticValidator

LockItem = Union[str, Dict[str, str]]
FrontmatterValue = Union[str, List[LockItem]]

PARSE_RULE = "Plan frontmatter must be parseable"
_KEY_VALUE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(?:\s+(.*))?$")


class FrontmatterError(ValueError):
    """Raised when a plan's frontmatter does not match the template shape."""


def _scalar(raw: str) -> str:
    """Return a scalar value without quotes and without a trailing '# comment'."""
    raw = raw.strip()
    if raw[:1] in ("'", '"'):
        end = raw.find(raw[0], 1)
        if end == -1:
            raise FrontmatterError(f"unterminated quote in value: {raw}")
        return raw[1:end]
    hash_at = raw.find(" #")
    if hash_at != -1:
        raw = raw[:hash_at]
    return "" if raw.startswith("#") else raw.strip()


def parse_frontmatter(content: str) -> Dict[str, FrontmatterValue]:
    """Parse the frontmatter shape of .ai/templates/03-execution-plan.md.

    Supports scalar 'key: value' lines and lists whose items are either
    '- "path"' or '- path: "..."' with optional indented sub-keys.
    Raises FrontmatterError on anything else.
    """
    lines = content.splitlines()
    if not lines or lines[0].strip() != "---":
        raise FrontmatterError("file does not start with '---'")
    try:
        close = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise FrontmatterError("frontmatter has no closing '---'") from None

    data: Dict[str, FrontmatterValue] = {}
    list_key = None  # key whose value is the list being read
    current: Union[Dict[str, str], None] = None  # dict item being read

    for number, line in enumerate(lines[1:close], start=2):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indented = line[0] in (" ", "\t")

        if not indented:
            match = _KEY_VALUE.match(stripped)
            if not match:
                raise FrontmatterError(f"line {number}: expected 'key: value'")
            key, value = match.group(1), _scalar(match.group(2) or "")
            current = None
            if value:
                data[key] = value
                list_key = None
            else:
                data[key] = []
                list_key = key
            continue

        if list_key is None:
            raise FrontmatterError(f"line {number}: indented line outside a list")
        items = data[list_key]
        assert isinstance(items, list)

        if stripped.startswith("- ") or stripped == "-":
            body = stripped[1:].strip()
            match = _KEY_VALUE.match(body)
            if match and body[:1] not in ("'", '"'):
                current = {match.group(1): _scalar(match.group(2) or "")}
                items.append(current)
            else:
                value = _scalar(body)
                if not value:
                    raise FrontmatterError(f"line {number}: empty list item")
                current = None
                items.append(value)
            continue

        match = _KEY_VALUE.match(stripped)
        if current is None or not match:
            raise FrontmatterError(f"line {number}: unexpected line in list '{list_key}'")
        current[match.group(1)] = _scalar(match.group(2) or "")

    return data


class LockValidator(BaseAgenticValidator):
    rule_name: str = "Multi-agent file lock collision"
    validator_name: str = "check_locks"

    def execute_validation(self):
        plans_dir = os.path.join(self.repo_root, "docs", "plans")
        active_locks: Dict[str, str] = {}  # file_path -> plan_file
        plan_files = sorted(glob.glob(os.path.join(plans_dir, "PLAN-*.md")))

        for p in plan_files:
            rel_p = os.path.relpath(p, self.repo_root).replace(os.sep, "/")
            self.checked_count += 1

            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = parse_frontmatter(f.read())
                locked_files = data.get("locked_files", [])
                if not isinstance(locked_files, list):
                    raise FrontmatterError("'locked_files' must be a list")
            except (OSError, UnicodeDecodeError, FrontmatterError) as exc:
                self.add_violation(
                    file=rel_p,
                    rule=PARSE_RULE,
                    message=f"Cannot read plan frontmatter: {exc}",
                    fix="Fix the frontmatter so it matches .ai/templates/03-execution-plan.md.",
                )
                continue

            if data.get("status") != "in_progress":
                continue

            for item in locked_files:
                path = item.get("path", "") if isinstance(item, dict) else item
                clean_path = path.strip().replace(os.sep, "/")
                if not clean_path:
                    self.add_violation(
                        file=rel_p,
                        rule=PARSE_RULE,
                        message="A 'locked_files' item has no path.",
                        fix="Give every locked_files item a 'path'.",
                    )
                    continue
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

        self.metadata["active_locks_count"] = len(active_locks)
        self.metadata["active_locks"] = sorted(active_locks.keys())


if __name__ == "__main__":
    sys.exit(LockValidator.main())
