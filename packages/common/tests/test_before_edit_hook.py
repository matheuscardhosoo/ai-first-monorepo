"""Tests for .claude/hooks/before-edit.sh (stdlib unittest only).

Each test feeds Claude Code's PreToolUse JSON on stdin. The registry is a bare
temporary `origin`; the real origin is never touched.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
HOOK = os.path.join(REPO_ROOT, ".claude", "hooks", "before-edit.sh")
SETTINGS = os.path.join(REPO_ROOT, ".claude", "settings.json")


def _load_registry():
    path = os.path.join(REPO_ROOT, ".ai", "scripts", "lock_registry.py")
    spec = importlib.util.spec_from_file_location("lock_registry", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["lock_registry"] = module
    spec.loader.exec_module(module)
    return module


lock_registry = _load_registry()

OTHER_FILE = "packages/x/locked.py"
MINE_FILE = "packages/x/mine.py"
FREE_FILE = "packages/x/free.py"


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def _payload(path, tool="Edit"):
    return json.dumps({
        "session_id": "s",
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": {"file_path": path, "old_string": "a", "new_string": "b"},
    })


class BeforeEditHookTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = self._tmp.name
        origin = os.path.join(tmp, "origin.git")
        _git(tmp, "init", "-q", "--bare", origin)
        self.root = os.path.join(tmp, "root")
        other = os.path.join(tmp, "other")
        _git(tmp, "clone", "-q", origin, self.root)
        _git(tmp, "clone", "-q", origin, other)
        lock_registry.acquire(other, "PLAN-OTHER-01", [OTHER_FILE], agent="agent-other", branch="other")
        lock_registry.acquire(self.root, "PLAN-MINE-01", [MINE_FILE], agent="agent-mine", branch="mine")

    def run_hook(self, stdin, plan="PLAN-MINE-01"):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root, AI_PLAN_ID=plan)
        return subprocess.run([HOOK], input=stdin, capture_output=True, text=True, env=env,
                              timeout=30, check=False)

    def test_other_plan_lock_denies(self):
        result = self.run_hook(_payload(OTHER_FILE))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("PLAN-OTHER-01", result.stderr)
        self.assertIn(OTHER_FILE, result.stderr)

    def test_absolute_path_is_resolved(self):
        for tool in ("Edit", "Write", "MultiEdit"):
            result = self.run_hook(_payload(os.path.join(self.root, OTHER_FILE), tool))
            self.assertEqual(result.returncode, 2, tool)

    def test_own_lock_allows(self):
        result = self.run_hook(_payload(MINE_FILE))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout, "")

    def test_unlocked_path_warns(self):
        result = self.run_hook(_payload(FREE_FILE))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(FREE_FILE, result.stderr)
        self.assertIn("make lock-acquire PLAN=PLAN-MINE-01", result.stderr)
        context = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(context["hookEventName"], "PreToolUse")
        self.assertNotIn("permissionDecision", context)
        self.assertIn(FREE_FILE, context["additionalContext"])

    def test_no_plan_id_warns(self):
        result = self.run_hook(_payload(OTHER_FILE), plan="")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("no plan id", result.stderr)

    def test_plan_id_file_in_worktree(self):
        os.makedirs(os.path.join(self.root, ".ai", "cache"), exist_ok=True)
        with open(os.path.join(self.root, ".ai", "cache", "plan-id"), "w", encoding="utf-8") as f:
            f.write("PLAN-MINE-01\n")
        self.assertEqual(self.run_hook(_payload(MINE_FILE), plan="").returncode, 0)
        self.assertEqual(self.run_hook(_payload(OTHER_FILE), plan="").returncode, 2)

    def test_outside_domains_is_silent(self):
        result = self.run_hook(_payload("docs/notes.md"))
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_unreachable_registry_warns(self):
        _git(self.root, "remote", "set-url", "origin", os.path.join(self._tmp.name, "missing.git"))
        result = self.run_hook(_payload(OTHER_FILE))
        self.assertEqual(result.returncode, 0)
        self.assertIn("not checked", result.stderr)

    def test_edit_in_another_worktree_uses_that_worktree(self):
        """PR 55 review F1: an agent-start worktree lives outside CLAUDE_PROJECT_DIR."""
        for args in (("config", "user.email", "t@example.com"), ("config", "user.name", "t"),
                     ("commit", "-q", "--allow-empty", "-m", "base")):
            _git(self.root, *args)
        worktree = os.path.join(self._tmp.name, "root-wt", "PLAN-MINE-01")
        _git(self.root, "worktree", "add", "-q", "-b", "mine", worktree)
        os.makedirs(os.path.join(worktree, ".ai", "cache"))
        with open(os.path.join(worktree, ".ai", "cache", "plan-id"), "w", encoding="utf-8") as f:
            f.write("PLAN-MINE-01\n")
        blocked = self.run_hook(_payload(os.path.join(worktree, OTHER_FILE)), plan="")
        self.assertEqual(blocked.returncode, 2, blocked.stderr)
        self.assertIn("PLAN-OTHER-01", blocked.stderr)
        allowed = self.run_hook(_payload(os.path.join(worktree, MINE_FILE)), plan="")
        self.assertEqual((allowed.returncode, allowed.stderr), (0, ""))

    def test_bad_input_never_blocks(self):
        for stdin in ("", "not json", json.dumps({"tool_input": {}})):
            self.assertEqual(self.run_hook(stdin).returncode, 0, stdin)

    def make_worktree(self):
        for args in (("config", "user.email", "t@example.com"), ("config", "user.name", "t"),
                     ("commit", "-q", "--allow-empty", "-m", "base")):
            _git(self.root, *args)
        worktree = os.path.join(self._tmp.name, "root-wt", "PLAN-MINE-01")
        _git(self.root, "worktree", "add", "-q", "-b", "mine", worktree)
        os.makedirs(os.path.join(worktree, ".ai", "cache"))
        with open(os.path.join(worktree, ".ai", "cache", "plan-id"), "w", encoding="utf-8") as f:
            f.write("PLAN-MINE-01\n")
        return worktree

    def test_worktree_plan_id_wins_over_session_env(self):
        """PR 55 re-review R4: the session exported another plan; the edited worktree's plan decides."""
        worktree = self.make_worktree()
        allowed = self.run_hook(_payload(os.path.join(worktree, MINE_FILE)), plan="PLAN-OTHER-01")
        self.assertEqual((allowed.returncode, allowed.stderr), (0, ""))

    def test_registry_module_comes_from_the_edited_worktree(self):
        """PR 55 re-review R5: the worktree's own lock rules apply, not the project folder's."""
        worktree = self.make_worktree()
        scripts = os.path.join(worktree, ".ai", "scripts")
        os.makedirs(scripts, exist_ok=True)
        with open(os.path.join(scripts, "lock_registry.py"), "w", encoding="utf-8") as f:
            f.write("def current_plan(root):\n    return ''\n")
        result = self.run_hook(_payload(os.path.join(worktree, OTHER_FILE)), plan="")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("no plan id", result.stderr)

    def test_settings_register_the_hook(self):
        with open(SETTINGS, encoding="utf-8") as f:
            settings = json.load(f)
        entries = settings["hooks"]["PreToolUse"]
        self.assertEqual(entries[0]["matcher"], "Edit|Write|MultiEdit")
        self.assertIn("before-edit.sh", entries[0]["hooks"][0]["command"])
        self.assertTrue(os.access(HOOK, os.X_OK))


if __name__ == "__main__":
    unittest.main()
