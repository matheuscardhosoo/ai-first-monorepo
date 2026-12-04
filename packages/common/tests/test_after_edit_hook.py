"""Tests for .claude/hooks/after-edit.sh (stdlib unittest only)."""

import json
import os
import subprocess
import tempfile
import time
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
HOOK = os.path.join(REPO_ROOT, ".claude", "hooks", "after-edit.sh")

LOCKED = "packages/demo/locked.py"
UNLOCKED = "packages/demo/unlocked.py"

PLAN = """---
plan_id: "PLAN-TEST-01"
status: "in_progress"
locked_files:
  - path: "{path}"
    mode: "exclusive"
---
# Plan
"""


def _run(stdin: str, project_dir: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, CLAUDE_PROJECT_DIR=project_dir)
    return subprocess.run(
        [HOOK], input=stdin, capture_output=True, text=True, env=env, timeout=10, check=False
    )


MAKEFILE = "index-context:\n\t@touch .indexed\n"
LOCK_DIR = os.path.join(".ai", "cache", "index-context.lock")


def _wait_for(path: str, seconds: float = 3.0) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if os.path.exists(path):
            return True
        time.sleep(0.05)
    return os.path.exists(path)


def _edit(path: str) -> str:
    return json.dumps({"tool_name": "Edit", "tool_input": {"file_path": path}})


class AfterEditHookTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = self._tmp.name
        os.makedirs(os.path.join(self.root, "docs", "plans"))
        with open(os.path.join(self.root, "docs", "plans", "PLAN-TEST-01.md"), "w", encoding="utf-8") as f:
            f.write(PLAN.format(path=LOCKED))
        with open(os.path.join(self.root, "Makefile"), "w", encoding="utf-8") as f:
            f.write(MAKEFILE)
        self.marker = os.path.join(self.root, ".indexed")

    def test_agents_md_edit(self) -> None:
        result = _run(_edit(os.path.join(self.root, "AGENTS.md")), self.root)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "")
        self.assertTrue(_wait_for(self.marker), "index-context did not run")

    def test_unlocked_domain_agents_md(self) -> None:
        result = _run(_edit(os.path.join(self.root, "packages", "demo", "AGENTS.md")), self.root)
        self.assertEqual(result.returncode, 0)
        context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("packages/demo/AGENTS.md", context)
        self.assertTrue(_wait_for(self.marker), "index-context did not run")

    def test_index_refresh_skipped_while_locked(self) -> None:
        os.makedirs(os.path.join(self.root, LOCK_DIR))
        result = _run(_edit(os.path.join(self.root, "AGENTS.md")), self.root)
        self.assertEqual(result.returncode, 0)
        self.assertFalse(_wait_for(self.marker, seconds=1.0), "refresh ran while another held the lock")

    def test_locked_file(self) -> None:
        result = _run(_edit(os.path.join(self.root, LOCKED)), self.root)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "")

    def test_unlocked_file(self) -> None:
        result = _run(_edit(UNLOCKED), self.root)
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(payload["hookSpecificOutput"]["hookEventName"], "PostToolUse")
        self.assertIn(UNLOCKED, context)
        self.assertIn("make check-locks", context)

    def test_file_outside_domains(self) -> None:
        result = _run(_edit("docs/notes.md"), self.root)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "")

    def test_malformed_input(self) -> None:
        for stdin in ("not json", "", "[]", '{"tool_input": null}', '{"tool_input": {"file_path": 3}}'):
            with self.subTest(stdin=stdin):
                result = _run(stdin, self.root)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
