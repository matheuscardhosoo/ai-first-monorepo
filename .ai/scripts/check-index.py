#!/usr/bin/env python3
"""
Generated index freshness check.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Enforces:
- INDEX.json and MAP.md at the repo root match what `make index-context` builds
  from the current AGENTS.md files.
- The `generated_at` key of INDEX.json is ignored.
- AGENTS.md files inside a nested checkout (a directory below the root that holds
  a `.git` file or folder) and inside .claude/worktrees/ are ignored.
- The check builds the expected index in memory and writes no file.
"""

import json
import os
import sys
from typing import Any, Dict, List, Optional

current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(os.path.dirname(current_dir))
for extra in (os.path.join(repo_root, "packages", "common"), os.path.join(repo_root, "packages", "context-router")):
    if extra not in sys.path:
        sys.path.insert(0, extra)

from agentic_validator import BaseAgenticValidator
from context_router import RepositoryContextScanner

INDEX_FILE = "INDEX.json"
MAP_FILE = "MAP.md"
VOLATILE_KEYS = ("generated_at",)
WORKTREE_DIRS = (".claude/worktrees/",)
FIX = (
    "Run make index-context, then stage INDEX.json and MAP.md with your AGENTS.md change. "
    "make index-context also reads AGENTS.md files in nested worktrees (.claude/worktrees/): "
    "run it from a checkout without nested worktrees."
)


def _without_volatile(data: Dict[str, Any]) -> Dict[str, Any]:
    return {key: value for key, value in data.items() if key not in VOLATILE_KEYS}


def _in_nested_checkout(repo_root: str, rel_path: str) -> bool:
    """True when the file is in .claude/worktrees/ or below a directory that holds a .git entry."""
    rel_path = rel_path.replace("\\", "/")
    if rel_path.startswith(WORKTREE_DIRS):
        return True
    parts = rel_path.split("/")[:-1]
    for depth in range(1, len(parts) + 1):
        if os.path.exists(os.path.join(repo_root, *parts[:depth], ".git")):
            return True
    return False


def _own_files(repo_root: str, scanned: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [item for item in scanned if not _in_nested_checkout(repo_root, item["path"])]


class IndexValidator(BaseAgenticValidator):
    rule_name: str = "INDEX.json and MAP.md match the AGENTS.md files"
    validator_name: str = "check_index"

    def _read(self, name: str) -> Optional[str]:
        """Return the file text, or record a violation and return None."""
        self.checked_count += 1
        path = os.path.join(self.repo_root, name)
        if not os.path.isfile(path):
            self.add_violation(file=name, message=f"{name} is missing: run make index-context.", fix=FIX)
            return None
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def _stale(self, name: str) -> None:
        self.add_violation(
            file=name,
            message=f"{name} does not match the AGENTS.md files: run make index-context.",
            fix=FIX,
        )

    def execute_validation(self) -> None:
        scanner = RepositoryContextScanner(self.repo_root)
        expected_index = scanner.build_topological_map(_own_files(self.repo_root, scanner.scan()))
        expected_map = scanner.render_markdown_map(expected_index)

        index_text = self._read(INDEX_FILE)
        if index_text is not None:
            try:
                actual_index = json.loads(index_text)
            except json.JSONDecodeError:
                actual_index = None
            if not isinstance(actual_index, dict) or _without_volatile(actual_index) != _without_volatile(
                expected_index
            ):
                self._stale(INDEX_FILE)

        map_text = self._read(MAP_FILE)
        if map_text is not None and map_text != expected_map:
            self._stale(MAP_FILE)


if __name__ == "__main__":
    sys.exit(IndexValidator.main())
