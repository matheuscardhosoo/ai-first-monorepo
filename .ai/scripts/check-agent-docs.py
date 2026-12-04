#!/usr/bin/env python3
"""
Agent Instruction Drift Auditor.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Enforces:
- AGENTS.md is the only file with project guidance.
- CLAUDE.md and GEMINI.md are thin wrappers that import AGENTS.md.
- Legacy instruction files (.cursorrules, guidelines.md) do not exist.
"""

import os
import sys
from typing import List, Optional

# Ensure script can locate base validator
current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(os.path.dirname(current_dir))
common_dir = os.path.join(repo_root, "packages", "common")
if common_dir not in sys.path:
    sys.path.insert(0, common_dir)
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from agentic_validator import BaseAgenticValidator

CANONICAL = "AGENTS.md"
WRAPPERS = {"CLAUDE.md": "@AGENTS.md", "GEMINI.md": "@./AGENTS.md"}
FORBIDDEN = (".cursorrules", "guidelines.md")
MAX_WRAPPER_BYTES = 1500


class AgentDocsValidator(BaseAgenticValidator):
    rule_name: str = "Single source of truth for agent instructions"
    validator_name: str = "check_agent_docs"

    def _read_lines(self, name: str) -> Optional[List[str]]:
        """Return the file's lines, or record a violation and return None."""
        self.checked_count += 1
        path = os.path.join(self.repo_root, name)
        if not os.path.isfile(path):
            self.add_violation(file=name, message=f"{name} does not exist.", fix=f"Restore {name}.")
            return None
        with open(path, "r", encoding="utf-8") as f:
            return [line.rstrip() for line in f.read().splitlines()]

    def execute_validation(self):
        canonical = self._read_lines(CANONICAL) or []
        headings = {line for line in canonical if line.startswith("## ")}

        for name, import_line in WRAPPERS.items():
            lines = self._read_lines(name)
            if lines is None:
                continue
            if import_line not in lines:
                self.add_violation(
                    file=name,
                    message=f"Missing the line '{import_line}'.",
                    fix=f"Add '{import_line}' on its own line.",
                )
            size = os.path.getsize(os.path.join(self.repo_root, name))
            if size > MAX_WRAPPER_BYTES:
                self.add_violation(
                    file=name,
                    message=f"File is {size} bytes; the limit is {MAX_WRAPPER_BYTES}.",
                    fix=f"Move project guidance to {CANONICAL}.",
                )
            for number, line in enumerate(lines, start=1):
                if line in headings:
                    self.add_violation(
                        file=name,
                        line=number,
                        message=f"Heading '{line}' duplicates {CANONICAL}.",
                        fix=f"Delete the section. {CANONICAL} is imported by '{import_line}'.",
                    )

        for name in FORBIDDEN:
            self.checked_count += 1
            if os.path.lexists(os.path.join(self.repo_root, name)):
                self.add_violation(
                    file=name,
                    message=f"{name} must not exist.",
                    fix=f"Delete {name}. Put guidance in {CANONICAL}.",
                )


if __name__ == "__main__":
    sys.exit(AgentDocsValidator.main())
