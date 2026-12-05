#!/usr/bin/env python3
"""
Template map check (`make check-template`, part of `make verify`). Behaviors @B-004-1, @B-004-3.

In the template (`template` is null in .ai/template-sync/project.json):
- every tracked file (`git ls-files`, intent-to-add included) belongs to exactly 1 group of
  .ai/template-sync/files.json;
- no shared file, and no starter file outside `reset_on_onboard`, cites a template history id
  (the upper-case head of a history file name, or `<PREFIX>-<digits>`) or holds the issue prefix
  in another form than the placeholder `<PREFIX>-NN`. project.json itself holds the prefix and is skipped;
- .ai/template-sync/evals-shared.json holds min 2 eval questions for each shared package (a package
  whose `packages/<name>/AGENTS.md` is shared), so a product keeps a non-empty eval set after onboarding.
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
SHARED_QUESTIONS_FILE = ".ai/template-sync/evals-shared.json"


def is_product(project: template_sync.Project) -> bool:
    """A product repository records its template origin; the template itself does not."""
    return project["template"] is not None


class TemplateMapValidator(BaseAgenticValidator):
    rule_name: str = (
        "Every tracked template file belongs to exactly 1 group in .ai/template-sync/files.json, "
        "no shared or kept starter file cites a template history id, "
        "and every shared package has min 2 shared eval questions"
    )
    validator_name: str = "check_template"
    prefix: str = ""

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
            self.prefix = project["identity"]["issue_prefix"]
        except (OSError, ValueError) as exc:
            self.add_violation(file=PROJECT_FILE, message=str(exc),
                               fix="Restore project.json to the template identity contract (ADR 0005).")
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
            self.add_violation(file=MAP_FILE, message=str(exc), fix="Fix files.json to the file map contract (ADR 0005).")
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
        if report.ok:
            self._check_history_ids(paths, file_map)
        self._check_shared_questions(paths, file_map)

    def _check_shared_questions(self, paths: List[str], file_map: template_sync.FileMap) -> None:
        packages = template_sync.shared_packages(file_map, paths)
        if not packages:
            return
        try:
            questions = template_sync.parse_questions(self._read_json(SHARED_QUESTIONS_FILE))
        except (OSError, ValueError) as exc:
            self.add_violation(file=SHARED_QUESTIONS_FILE, message=f"{SHARED_QUESTIONS_FILE}: {exc}",
                               fix="Write the shared eval questions as a JSON list of question objects.")
            return
        for package, count in template_sync.shared_question_gaps(questions, packages):
            self.add_violation(
                file=SHARED_QUESTIONS_FILE,
                message=f"{package} has {count} shared eval question(s); the minimum is "
                        f"{template_sync.SHARED_QUESTIONS_MIN}.",
                fix=f"Add questions with expected_domain {package!r} to {SHARED_QUESTIONS_FILE}.",
            )
        self.metadata["shared_questions"] = len(questions)

    def _scanned(self, path: str, file_map: template_sync.FileMap) -> bool:
        if path == PROJECT_FILE:
            return False
        group = template_sync.resolve_path(path, file_map).group
        return group == "shared" or (group == "starter" and path not in file_map["reset_on_onboard"])

    def _read_text(self, path: str) -> str:
        full = os.path.join(self.repo_root, path)
        if os.path.islink(full) or not os.path.isfile(full):
            return ""
        try:
            with open(full, "r", encoding="utf-8") as handle:
                return handle.read()
        except UnicodeDecodeError:
            return ""

    def _check_history_ids(self, paths: List[str], file_map: template_sync.FileMap) -> None:
        history = [p for p in paths if template_sync.resolve_path(p, file_map).group == "history"]
        ids = template_sync.history_ids(history)
        placeholder = f"{self.prefix}-NN"
        scanned = 0
        for path in paths:
            if not self._scanned(path, file_map):
                continue
            scanned += 1
            for cite in template_sync.find_citations(self._read_text(path), ids, self.prefix):
                if cite.kind == "history_id":
                    message = f"{path}:{cite.line} cites template history id {cite.text}."
                else:
                    message = f"{path}:{cite.line} holds the template prefix as {cite.text}."
                self.add_violation(
                    file=path,
                    line=cite.line,
                    message=message,
                    fix=f"Use a placeholder ({placeholder}, PLAN-{placeholder}-01) or remove the citation.",
                )
        self.metadata["history_ids"] = len(ids)
        self.metadata["scanned_files"] = scanned


if __name__ == "__main__":
    sys.exit(TemplateMapValidator.main())
