"""Tests for .ai/scripts/check-knowledge.py (stdlib unittest only)."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "check-knowledge.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_knowledge", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check_knowledge = _load_module()


def entry(number: int, enforced: bool = True) -> str:
    lines = [
        f"### R-{number:03d} — Rule {number}",
        "- Learned: 2026-12-03 (XYZ-02)",
        "- Evidence: something failed.",
        "- Rule: do the thing.",
    ]
    if enforced:
        lines.append("- Enforced by: `make verify`")
    return "\n".join(lines) + "\n\n"


class CheckKnowledgeTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.write("AGENTS.md", "# Root\n")
        self.write("Makefile", "verify:\n")
        self.write("docs/knowledge/lessons-learned.md", "# Lessons\n\n" + entry(1) + entry(2))
        self.write("CHANGELOG.md", "# Changelog\n\n## [Unreleased]\n- XYZ-02: gates fail.\n")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, name: str, text: str) -> None:
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_check(self) -> tuple:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_knowledge.KnowledgeValidator.main(["--root", self.root])
        return code, json.loads(out.getvalue())

    def test_valid_files_pass(self) -> None:
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["metadata"]["entries"], 2)

    def test_missing_enforced_by_fails_naming_entry(self) -> None:
        self.write("docs/knowledge/lessons-learned.md", "# Lessons\n\n" + entry(1) + entry(2, enforced=False))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        messages = [v["message"] for v in payload["violations"]]
        self.assertEqual(len(messages), 1)
        self.assertIn("R-002", messages[0])
        self.assertIn("Enforced by", messages[0])

    def test_duplicate_id_fails(self) -> None:
        self.write("docs/knowledge/lessons-learned.md", "# Lessons\n\n" + entry(1) + entry(1))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertTrue(any("duplicate" in v["message"] for v in payload["violations"]))

    def test_gap_in_ids_fails(self) -> None:
        self.write("docs/knowledge/lessons-learned.md", "# Lessons\n\n" + entry(1) + entry(3))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertTrue(any("R-003" in v["message"] and "R-002" in v["message"] for v in payload["violations"]))

    def test_no_entries_fails(self) -> None:
        self.write("docs/knowledge/lessons-learned.md", "# Lessons\n")
        code, _ = self.run_check()
        self.assertEqual(code, 1)

    def test_missing_unreleased_fails(self) -> None:
        self.write("CHANGELOG.md", "# Changelog\n\n## [1.0.0] - 2026-12-01\n- x\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["CHANGELOG.md"])

    def test_missing_changelog_fails(self) -> None:
        os.remove(os.path.join(self.root, "CHANGELOG.md"))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["CHANGELOG.md"])


if __name__ == "__main__":
    unittest.main()
