"""Tests for .ai/scripts/check-agent-docs.py (stdlib unittest only)."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "check-agent-docs.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_agent_docs", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check_agent_docs = _load_module()


class CheckAgentDocsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.write("AGENTS.md", "# Spec\n\n## 1. Topology\n\ntext\n")
        self.write("CLAUDE.md", "# CLAUDE.md\n\n@AGENTS.md\n")
        self.write("GEMINI.md", "# GEMINI.md\n\n@./AGENTS.md\n")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, text):
        with open(os.path.join(self.root, name), "w", encoding="utf-8") as f:
            f.write(text)

    def run_check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_agent_docs.AgentDocsValidator.main(["--root", self.root])
        return code, json.loads(out.getvalue())["violations"]

    def assert_single_violation(self, file):
        code, violations = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in violations], [file])
        return violations[0]

    def test_thin_wrappers_pass(self):
        self.assertEqual(self.run_check(), (0, []))

    def test_claude_without_import_line(self):
        self.write("CLAUDE.md", "# CLAUDE.md\n\nSee @AGENTS.md for rules.\n")
        self.assert_single_violation("CLAUDE.md")

    def test_gemini_without_import_line(self):
        self.write("GEMINI.md", "# GEMINI.md\n\n@AGENTS.md\n")
        self.assert_single_violation("GEMINI.md")

    def test_missing_wrapper(self):
        os.remove(os.path.join(self.root, "GEMINI.md"))
        self.assert_single_violation("GEMINI.md")

    def test_size_limit_is_1500_bytes(self):
        base = "@AGENTS.md\n"
        self.write("CLAUDE.md", base + "x" * (1500 - len(base)))
        self.assertEqual(self.run_check(), (0, []))
        self.write("CLAUDE.md", base + "x" * (1501 - len(base)))
        self.assert_single_violation("CLAUDE.md")

    def test_oversized_gemini(self):
        self.write("GEMINI.md", "@./AGENTS.md\n" + "x" * 1500)
        self.assert_single_violation("GEMINI.md")

    def test_cursorrules_exists(self):
        self.write(".cursorrules", "rules\n")
        self.assert_single_violation(".cursorrules")

    def test_guidelines_exists(self):
        self.write("guidelines.md", "rules\n")
        self.assert_single_violation("guidelines.md")

    def test_duplicated_heading_is_named(self):
        for name, line in (("CLAUDE.md", "@AGENTS.md"), ("GEMINI.md", "@./AGENTS.md")):
            with self.subTest(name=name):
                self.setUp()
                self.write(name, line + "\n## 1. Topology\n")
                violation = self.assert_single_violation(name)
                self.assertIn("## 1. Topology", violation["message"])

    def test_missing_agents_md(self):
        os.remove(os.path.join(self.root, "AGENTS.md"))
        self.assert_single_violation("AGENTS.md")


if __name__ == "__main__":
    unittest.main()
