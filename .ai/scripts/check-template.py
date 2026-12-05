#!/usr/bin/env python3
"""
Template map check (`make check-template`, part of `make verify`). SPEC-004 @B-004-1.

In the template (`template` is null in .ai/template-sync/project.json): every tracked file
(`git ls-files`, intent-to-add included) belongs to exactly 1 group of .ai/template-sync/files.json.
In a product repository (`template` is set) it prints status SKIP and exits 0.

Thin shell around the pure core in template_sync.py. JSON output only; exit 0 = PASS or SKIP, 1 = FAIL.
"""

import json
import os
import subprocess
import sys
from typing import List

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from base_validator import BaseAgenticValidator  # noqa: E402
import template_sync  # noqa: E402

MAP_FILE = ".ai/template-sync/files.json"
PROJECT_FILE = ".ai/template-sync/project.json"


def is_product(project: template_sync.Project) -> bool:
    """A product repository records its template origin; the template itself does not."""
    return project["template"] is not None


class TemplateMapValidator(BaseAgenticValidator):
    rule_name: str = "Every tracked template file belongs to exactly 1 group in .ai/template-sync/files.json"
    validator_name: str = "check_template"

    def _read_json(self, rel: str) -> object:
        with open(os.path.join(self.repo_root, rel), "r", encoding="utf-8") as handle:
            return json.load(handle)

    def _tracked_paths(self) -> List[str]:
        out = subprocess.run(
            ["git", "ls-files", "-z"], cwd=self.repo_root, check=True, capture_output=True
        ).stdout.decode("utf-8")
        return [p for p in out.split("\0") if p]

    def run(self) -> int:
        try:
            project = template_sync.parse_project(self._read_json(PROJECT_FILE))
        except (OSError, ValueError) as exc:
            self.add_violation(file=PROJECT_FILE, message=str(exc),
                               fix="Restore project.json to the SPEC-004 2.3 contract.")
            return super().run()
        if is_product(project):
            print(json.dumps({
                "status": "SKIP",
                "rule": self.rule_name,
                "violations": [],
                "checked_items": 0,
                "metadata": {"reason": "template is set in project.json: this is a product repository"},
            }, indent=2))
            return 0
        return super().run()

    def execute_validation(self) -> None:
        if self.violations:
            return
        try:
            file_map = template_sync.parse_file_map(self._read_json(MAP_FILE))
        except (OSError, ValueError) as exc:
            self.add_violation(file=MAP_FILE, message=str(exc), fix="Fix files.json to the SPEC-004 2.3 contract.")
            return
        paths = self._tracked_paths()
        report = template_sync.check_paths(paths, file_map)
        self.checked_count = len(paths)
        self.metadata["groups"] = report.counts
        groups = ", ".join(template_sync.GROUPS)
        for path in report.unmapped:
            self.add_violation(
                file=path,
                message=f"{path} is in no group of {MAP_FILE}.",
                fix=f"Add {path} (or its folder, ending in '/') to 1 group in {MAP_FILE}: {groups}.",
            )
        for path, tied in report.ties:
            self.add_violation(
                file=path,
                message=f"{path} ties between groups {', '.join(tied)}: the longest entry is in more than 1 group.",
                fix=f"Keep that entry in 1 group only, or add a longer entry for {path}.",
            )


if __name__ == "__main__":
    sys.exit(TemplateMapValidator.main())
