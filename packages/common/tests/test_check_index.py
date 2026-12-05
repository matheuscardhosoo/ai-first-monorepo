"""Tests for .ai/scripts/check-index.py (stdlib unittest only)."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "check-index.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_index", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check_index = _load_module()
# The script puts packages/context-router on sys.path; reuse its import to build fixtures.
RepositoryContextScanner = check_index.RepositoryContextScanner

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
        self.assertEqual(files, ["INDEX.json", "MAP.md"])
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

    def test_stale_map_only_fails(self):
        self.write("MAP.md", self.read("MAP.md") + "\nhand edit\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["MAP.md"])
        self.assertIn("run make index-context", payload["violations"][0]["message"])

    def test_invalid_index_json_fails(self):
        self.write("INDEX.json", "{not json")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["INDEX.json"])

    def test_nested_checkout_with_git_file_ignored(self):
        # Outside .claude/worktrees/, so only the .git rule can skip these files.
        worktree = os.path.join("nested", "wt")
        os.makedirs(self.path(os.path.join(worktree, "packages", "demo")))
        self.write(os.path.join(worktree, ".git"), "gitdir: /elsewhere/.git/worktrees/wt\n")
        self.write(os.path.join(worktree, "AGENTS.md"), AGENTS_MD)
        self.write(os.path.join(worktree, "packages", "demo", "AGENTS.md"), AGENTS_MD)
        code, payload = self.run_check()
        self.assertEqual((code, payload["violations"]), (0, []))

    def test_claude_worktrees_dir_ignored_without_git_file(self):
        worktree = os.path.join(".claude", "worktrees", "half-made")
        os.makedirs(self.path(worktree))
        self.write(os.path.join(worktree, "AGENTS.md"), AGENTS_MD)
        code, payload = self.run_check()
        self.assertEqual((code, payload["violations"]), (0, []))


if __name__ == "__main__":
    unittest.main()
