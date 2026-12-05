"""Tests for template history ids in shared files (stdlib unittest only).

Behavior @B-004-3: a history id in a shared file fails the template's full check.
The fixtures use the prefix XYZ, never the template's own prefix, so this file passes the check too.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from typing import Dict, List

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPTS = os.path.join(REPO_ROOT, ".ai", "scripts")
CHECK = os.path.join(SCRIPTS, "check-template.py")


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, filename))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


template_sync = _load("template_sync", "template_sync.py")

HISTORY_PATHS = [
    "docs/epics/EPIC-901-night-run.md",
    "docs/specs/SPEC-XYZ-12-parallel-agents.md",
    "docs/plans/PLAN-XYZ-21-01.md",
    "docs/rca/INC-2026-12-01-outage.md",
    "docs/evals/EVAL-2031-01-02-review-loop.md",
    "docs/plans/README.md",
    "docs/adr/0005-file-map.md",
    "docs/backlog/01-issue-protocol.md",
]


def _ids(paths: List[str]) -> List[str]:
    return sorted(template_sync.history_ids(paths))


class HistoryIdsTest(unittest.TestCase):
    def test_ids_are_the_upper_case_head_of_history_file_names(self) -> None:
        self.assertEqual(
            _ids(HISTORY_PATHS),
            ["EPIC-901", "EVAL-2031-01-02", "INC-2026-12-01", "PLAN-XYZ-21-01", "SPEC-XYZ-12"],
        )

    def test_names_without_a_digit_or_upper_case_head_give_no_id(self) -> None:
        self.assertEqual(_ids(["docs/plans/README.md", "docs/adr/0001-x.md", "docs/backlog/issues.tsv"]), [])


class FindCitationsTest(unittest.TestCase):
    ids = frozenset({"EPIC-901", "SPEC-XYZ-12", "PLAN-XYZ-21-01"})

    def find(self, text: str) -> List[tuple]:
        return [(c.line, c.text) for c in template_sync.find_citations(text, self.ids, "XYZ")]

    def test_a_history_id_is_found_with_its_line(self) -> None:
        self.assertEqual(self.find("intro\n# see SPEC-XYZ-12\n"), [(2, "SPEC-XYZ-12")])

    def test_the_longest_id_wins(self) -> None:
        self.assertEqual(self.find("make x PLAN=PLAN-XYZ-21-01\n"), [(1, "PLAN-XYZ-21-01")])

    def test_prefix_with_digits_is_a_history_id(self) -> None:
        self.assertEqual(self.find("fixed in XYZ-36.\n"), [(1, "XYZ-36")])

    def test_placeholders_are_allowed(self) -> None:
        self.assertEqual(self.find("title XYZ-NN: and PLAN-XYZ-NN-01 and <PREFIX>-NN\n"), [])

    def test_other_prefix_form_is_reported(self) -> None:
        self.assertEqual(self.find('re.compile(r"XYZ-\\d+")\n# XYZ roadmap\n'),
                         [(1, "XYZ-\\d+"), (2, "XYZ")])

    def test_prefix_inside_a_word_or_lower_case_is_ignored(self) -> None:
        self.assertEqual(self.find("XYZZY branch xyz-38-fix EPIC-9011\n"), [])


def _git(cwd: str, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


class CheckTemplateHistoryTest(unittest.TestCase):
    """@B-004-3 end to end: check-template.py on a temporary template repository."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        files: Dict[str, str] = {
            ".ai/template-sync/files.json": json.dumps({
                "schema": 1,
                "groups": {
                    "shared": [".ai/template-sync/files.json", ".ai/scripts/tool.py", "docs/specs/README.md"],
                    "starter": [".ai/template-sync/project.json", "CHANGELOG.md", "README.md"],
                    "example": [],
                    "history": ["docs/specs/"],
                },
                "reset_on_onboard": ["CHANGELOG.md"],
            }),
            ".ai/template-sync/project.json": json.dumps({
                "schema": 1,
                "identity": {"name": "tpl", "repository": "o/tpl", "description": "A template.",
                             "issue_prefix": "XYZ"},
                "version": "v0.0.0",
                "template": None,
            }),
            ".ai/scripts/tool.py": '"""Tool."""\n',
            "docs/specs/README.md": "# Specs\n",
            "docs/specs/SPEC-XYZ-12-parallel.md": "# SPEC-XYZ-12 keeps its id\n",
            "CHANGELOG.md": "- XYZ-37: reset on onboarding, so not scanned\n",
            "README.md": "# Template\n",
        }
        for rel, text in files.items():
            path = os.path.join(self.root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
        _git(self.root, "init", "-q")
        _git(self.root, "add", "-A")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_check(self) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([sys.executable, CHECK, "--root", self.root], capture_output=True, text=True)

    def write(self, rel: str, text: str) -> None:
        with open(os.path.join(self.root, rel), "a", encoding="utf-8") as handle:
            handle.write(text)

    def test_clean_template_passes(self) -> None:
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_history_id_in_a_shared_script_fails_and_names_file_line_and_id(self) -> None:
        self.write(".ai/scripts/tool.py", "# see SPEC-XYZ-12\n")
        result = self.run_check()
        self.assertEqual(result.returncode, 1, result.stdout)
        violations = json.loads(result.stdout)["violations"]
        self.assertEqual(len(violations), 1, violations)
        self.assertEqual(violations[0]["file"], ".ai/scripts/tool.py")
        self.assertEqual(violations[0]["line"], 2)
        self.assertIn("SPEC-XYZ-12", violations[0]["message"])

    def test_kept_starter_file_is_scanned(self) -> None:
        self.write("README.md", "Built in XYZ-40.\n")
        result = self.run_check()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("XYZ-40", result.stdout)

    def test_other_prefix_form_fails(self) -> None:
        self.write(".ai/scripts/tool.py", 'KEY = r"XYZ-\\d+"\n')
        result = self.run_check()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("XYZ-\\\\d+", result.stdout)


if __name__ == "__main__":
    unittest.main()
