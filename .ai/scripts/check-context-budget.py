#!/usr/bin/env python3
"""
Context Budget Auditor.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Enforces:
- Root AGENTS.md is at most 5,000 bytes (loaded into every session).
- Each apps/*/AGENTS.md and packages/*/AGENTS.md is at most 2,500 bytes.
- Root AGENTS.md contains no mermaid block (``` or ~~~ fence).
Reports bytes and bytes // 4 (estimated tokens) per file in metadata.
"""

import glob
import os
import sys

current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(os.path.dirname(current_dir))
common_dir = os.path.join(repo_root, "packages", "common")
if common_dir not in sys.path:
    sys.path.insert(0, common_dir)
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from agentic_validator import BaseAgenticValidator

ROOT_FILE = "AGENTS.md"
ROOT_MAX_BYTES = 5000
DOMAIN_MAX_BYTES = 2500
DOMAIN_GLOBS = ("apps/*/AGENTS.md", "packages/*/AGENTS.md")
MERMAID_FENCES = ("```mermaid", "~~~mermaid")


class ContextBudgetValidator(BaseAgenticValidator):
    rule_name: str = "AGENTS.md files stay inside their token budget"
    validator_name: str = "check_context_budget"

    def execute_validation(self):
        report = {}
        self.metadata["files"] = report

        root_path = os.path.join(self.repo_root, ROOT_FILE)
        if os.path.isfile(root_path):
            self._measure(ROOT_FILE, ROOT_MAX_BYTES, report)
            self._check_mermaid(root_path)
        else:
            self.add_violation(file=ROOT_FILE, message="Root AGENTS.md does not exist.", fix="Restore AGENTS.md.")

        for pattern in DOMAIN_GLOBS:
            for path in sorted(glob.glob(os.path.join(self.repo_root, pattern))):
                rel = os.path.relpath(path, self.repo_root).replace(os.sep, "/")
                self._measure(rel, DOMAIN_MAX_BYTES, report)

    def _measure(self, rel: str, limit: int, report: dict):
        self.checked_count += 1
        size = os.path.getsize(os.path.join(self.repo_root, rel))
        report[rel] = {"bytes": size, "tokens": size // 4, "limit_bytes": limit}
        if size > limit:
            self.add_violation(
                file=rel,
                message=f"File is {size} bytes (~{size // 4} tokens); the limit is {limit} bytes.",
                fix="Move detail to docs/ or .ai/ and link to it from the file.",
            )

    def _check_mermaid(self, path: str):
        self.checked_count += 1
        with open(path, "r", encoding="utf-8") as f:
            for number, line in enumerate(f, start=1):
                if line.lstrip().startswith(MERMAID_FENCES):
                    self.add_violation(
                        file=ROOT_FILE,
                        line=number,
                        message="Root AGENTS.md must not contain a mermaid block.",
                        fix="Move the diagram to docs/sdlc.md.",
                    )


if __name__ == "__main__":
    sys.exit(ContextBudgetValidator.main())
