#!/usr/bin/env python3
"""
Knowledge Loop Validator.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Enforces:
- docs/knowledge/lessons-learned.md has at least one `### R-<nnn>` entry.
- Every entry has the 4 bullet keys: Learned, Evidence, Rule, Enforced by.
- Entry ids are unique and sequential from R-001.
- CHANGELOG.md exists and has an `## [Unreleased]` section.
"""

import os
import re
import sys
from typing import List, Tuple

current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(os.path.dirname(current_dir))
common_dir = os.path.join(repo_root, "packages", "common")
if common_dir not in sys.path:
    sys.path.insert(0, common_dir)

from agentic_validator import BaseAgenticValidator

LESSONS_FILE = "docs/knowledge/lessons-learned.md"
CHANGELOG_FILE = "CHANGELOG.md"
REQUIRED_KEYS = ("Learned", "Evidence", "Rule", "Enforced by")
ENTRY_RE = re.compile(r"^### R-(\d{3,})\b")
KEY_RE = re.compile(r"^- ([A-Za-z ]+):")
UNRELEASED_RE = re.compile(r"^## \[Unreleased\]\s*$")


class KnowledgeValidator(BaseAgenticValidator):
    rule_name: str = "Lessons carry date, evidence and enforcement; CHANGELOG has Unreleased"
    validator_name: str = "check_knowledge"

    def execute_validation(self) -> None:
        self._check_lessons()
        self._check_changelog()

    def _parse_entries(self, lines: List[str]) -> List[Tuple[int, int, List[str]]]:
        """Return (id number, line number, bullet keys) per entry."""
        entries: List[Tuple[int, int, List[str]]] = []
        in_entry = False
        for number, line in enumerate(lines, start=1):
            match = ENTRY_RE.match(line)
            if match:
                entries.append((int(match.group(1)), number, []))
                in_entry = True
            elif line.startswith("#"):
                in_entry = False  # any other heading ends the current entry
            elif in_entry:
                key = KEY_RE.match(line)
                if key:
                    entries[-1][2].append(key.group(1).strip())
        return entries

    def _check_lessons(self) -> None:
        path = os.path.join(self.repo_root, LESSONS_FILE)
        if not os.path.isfile(path):
            self.add_violation(file=LESSONS_FILE, message="Lessons file does not exist.", fix="Restore it.")
            return
        with open(path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
        entries = self._parse_entries(lines)
        self.metadata["entries"] = len(entries)
        if not entries:
            self.add_violation(
                file=LESSONS_FILE,
                message="No `### R-<nnn>` entries found.",
                fix="Add entries in the format defined at the top of the file.",
            )
            return

        seen = set()
        expected = 1
        for ident, line, keys in entries:
            self.checked_count += 1
            label = f"R-{ident:03d}"
            if ident in seen:
                self.add_violation(
                    file=LESSONS_FILE, line=line,
                    message=f"{label} is a duplicate id.",
                    fix="Give the entry the next free id.",
                )
            elif ident != expected:
                self.add_violation(
                    file=LESSONS_FILE, line=line,
                    message=f"{label} breaks the sequence; expected R-{expected:03d}.",
                    fix="Number entries R-001, R-002, ... with no gaps.",
                )
            seen.add(ident)
            expected = max(expected, ident) + 1
            for key in REQUIRED_KEYS:
                if key not in keys:
                    self.add_violation(
                        file=LESSONS_FILE, line=line,
                        message=f"{label} is missing the `- {key}:` bullet.",
                        fix=f"Add `- {key}: ...`" + (" (or `review only`)." if key == "Enforced by" else "."),
                    )

    def _check_changelog(self) -> None:
        self.checked_count += 1
        path = os.path.join(self.repo_root, CHANGELOG_FILE)
        if not os.path.isfile(path):
            self.add_violation(file=CHANGELOG_FILE, message="CHANGELOG.md does not exist.",
                               fix="Create it in Keep a Changelog format with `## [Unreleased]`.")
            return
        with open(path, "r", encoding="utf-8") as f:
            if not any(UNRELEASED_RE.match(line) for line in f):
                self.add_violation(file=CHANGELOG_FILE, message="CHANGELOG.md has no `## [Unreleased]` section.",
                                   fix="Add `## [Unreleased]` above the latest release.")


if __name__ == "__main__":
    sys.exit(KnowledgeValidator.main())
