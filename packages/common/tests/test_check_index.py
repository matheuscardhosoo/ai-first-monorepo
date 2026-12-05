"""Tests for .ai/scripts/check-index.py (stdlib unittest only)."""

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "check-index.py")
ROUTER_DIR = os.path.join(REPO_ROOT, "packages", "context-router")
if ROUTER_DIR not in sys.path:
    sys.path.insert(0, ROUTER_DIR)

from context_router import RepositoryContextScanner  # noqa: E402


def _load_module():
    spec = importlib.util.spec_from_file_location("check_index", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check_index = _load_module()

AGENTS_MD = "# Demo rules\n\nDemo domain summary.\n\n## 1. Topology\n\ntext\n"


class CheckIndexTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.write("AGENTS.md", AGENTS_MD)
        scanner = RepositoryContextScanner(self.root)
        scanner.write_artifacts(scanner.scan())

    def tearDown(self):
        self._tmp.cleanup()

    def path(self, name):
        return os.path.join(self.root, name)

    def write(self, name, text):
        with open(self.path(name), "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, name):
        with open(self.path(name), "r", encoding="utf-8") as f:
            return f.read()

    def run_check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_index.IndexValidator.main(["--root", self.root])
        return code, json.loads(out.getvalue())

    def test_matching_index_passes(self):
        code, payload = self.run_check()
        self.assertEqual((code, payload["violations"]), (0, []))
        self.assertEqual(payload["checked_items"], 2)

    def test_stale_index_fails(self):
        before = (self.read("INDEX.json"), self.read("MAP.md"))
        self.write("AGENTS.md", AGENTS_MD + "\n## 2. New section\n\nmore text\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        files = sorted(v["file"] for v in payload["violations"])
        self.assertIn("INDEX.json", files)
        for violation in payload["violations"]:
            self.assertIn(violation["file"], violation["message"])
            self.assertIn("run make index-context", violation["message"])
        self.assertEqual((self.read("INDEX.json"), self.read("MAP.md")), before, "the check must write no file")

    def test_generated_at_ignored(self):
        data = json.loads(self.read("INDEX.json"))
        data["generated_at"] = "2000-01-01T00:00:00Z"
        self.write("INDEX.json", json.dumps(data, indent=2))
        code, payload = self.run_check()
        self.assertEqual((code, payload["violations"]), (0, []))
        self.assertEqual(payload["checked_items"], 2)

    def test_missing_index_fails(self):
        os.remove(self.path("INDEX.json"))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["INDEX.json"])
        self.assertIn("run make index-context", payload["violations"][0]["message"])
        self.assertFalse(os.path.exists(self.path("INDEX.json")), "the check must write no file")


if __name__ == "__main__":
    unittest.main()
