"""Tests for .ai/scripts/check-context-budget.py (stdlib unittest only)."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "check-context-budget.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_context_budget", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check_context_budget = _load_module()


class CheckContextBudgetTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.write("AGENTS.md", "# Root\n\nshort\n")
        self.write("packages/auth/AGENTS.md", "# Auth\n")
        self.write("apps/web/AGENTS.md", "# Web\n")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_context_budget.ContextBudgetValidator.main(["--root", self.root])
        return code, json.loads(out.getvalue())

    def test_clean_passes_and_reports(self):
        code, payload = self.run_check()
        self.assertEqual(code, 0)
        files = payload["metadata"]["files"]
        self.assertEqual(files["AGENTS.md"]["bytes"], len("# Root\n\nshort\n"))
        self.assertEqual(files["AGENTS.md"]["tokens"], len("# Root\n\nshort\n") // 4)
        self.assertIn("packages/auth/AGENTS.md", files)
        self.assertIn("apps/web/AGENTS.md", files)

    def test_root_over_budget(self):
        self.write("AGENTS.md", "x" * 5001)
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["AGENTS.md"])

    def test_root_at_budget_passes(self):
        self.write("AGENTS.md", "x" * 5000)
        code, _ = self.run_check()
        self.assertEqual(code, 0)

    def test_domain_over_budget(self):
        self.write("packages/auth/AGENTS.md", "x" * 2501)
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["packages/auth/AGENTS.md"])

    def test_mermaid_in_root(self):
        self.write("AGENTS.md", "# Root\n\n```mermaid\nflowchart TD\n```\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["AGENTS.md"])
        self.assertEqual(payload["violations"][0]["line"], 3)

    def test_tilde_mermaid_in_root(self):
        self.write("AGENTS.md", "# Root\n\n~~~mermaid\nflowchart TD\n~~~\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["AGENTS.md"])
        self.assertEqual(payload["violations"][0]["line"], 3)

    def test_missing_root(self):
        os.remove(os.path.join(self.root, "AGENTS.md"))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["AGENTS.md"])
        self.assertIn("does not exist", payload["violations"][0]["message"])


if __name__ == "__main__":
    unittest.main()
