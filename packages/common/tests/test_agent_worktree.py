"""Tests for .ai/scripts/agent-start.py and .ai/scripts/agent-finish.py.

Each test builds a bare `origin` and a main clone in a temp directory. The `ready`
label check and the GitHub merge check are stubbed; nothing touches the real origin.
"""

import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPTS = os.path.join(REPO_ROOT, ".ai", "scripts")
TEMPLATE = os.path.join(REPO_ROOT, ".ai", "templates", "03-execution-plan.md")


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, filename))
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


agent_start = _load("agent_start", "agent-start.py")
agent_finish = _load("agent_finish", "agent-finish.py")
lock_adopt = _load("lock_adopt", "lock-adopt.py")
lock_registry = sys.modules["lock_registry"]
P = agent_start._queue.ISSUE_PREFIX

ISSUE_BODY = """## Goal
Do a thing.

## Context to load
- `packages/x/README.md`

## Scope
1. Add the thing. — files: `packages/x/a.py`, `Makefile`
2. Test the thing. — files: `packages/x/tests/test_a.py`

## Acceptance criteria
- [ ] `make verify` -> exit 0
"""


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _issue(labels=("ready",)):
    return agent_start.Issue(number=99, title=f"{P}-99: Add the thing to x", labels=list(labels), body=ISSUE_BODY)


class RepoTestCase(unittest.TestCase):
    """A bare origin with one commit on master, and a main clone at <tmp>/main."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = os.path.realpath(self._tmp.name)
        self.origin = os.path.join(self.tmp, "origin.git")
        _git(self.tmp, "init", "-q", "--bare", "-b", "master", self.origin)
        seed = os.path.join(self.tmp, "seed")
        _git(self.tmp, "init", "-q", "-b", "master", seed)
        os.makedirs(os.path.join(seed, ".ai", "templates"))
        os.makedirs(os.path.join(seed, "docs", "plans"))
        shutil.copy(TEMPLATE, os.path.join(seed, ".ai", "templates", "03-execution-plan.md"))
        with open(os.path.join(seed, "docs", "plans", "README.md"), "w") as f:
            f.write("plans\n")
        with open(os.path.join(seed, ".gitignore"), "w") as f:
            f.write(".ai/cache/\n")
        for args in (("config", "user.email", "t@example.com"), ("config", "user.name", "t"),
                     ("add", "-A"), ("commit", "-q", "-m", "seed"),
                     ("remote", "add", "origin", self.origin), ("push", "-q", "origin", "master")):
            _git(seed, *args)
        self.main = os.path.join(self.tmp, "main")
        _git(self.tmp, "clone", "-q", self.origin, self.main)
        _git(self.main, "config", "user.email", "t@example.com")
        _git(self.main, "config", "user.name", "t")
        self.wt_root = os.path.join(self.tmp, "main-wt")

    def tearDown(self):
        self._tmp.cleanup()

    def start(self, issue=None, **kwargs):
        kwargs.setdefault("setup_commands", [])
        kwargs.setdefault("agent", "test-agent")
        return agent_start.Start(self.main, 99, fetch_issue=lambda n: issue or _issue(), out=io.StringIO(), **kwargs)

    def registry_plans(self):
        return sorted({e.record.plan for e in lock_registry.read_registry(self.main).values()})

    def worktrees(self):
        out = _git(self.main, "worktree", "list", "--porcelain")
        return [line.split(" ", 1)[1] for line in out.splitlines() if line.startswith("worktree ")]

    def branches(self):
        return _git(self.main, "for-each-ref", "--format=%(refname:short)", "refs/heads/").splitlines()


class StartTest(RepoTestCase):
    def test_start_creates_worktree_plan_and_locks(self):
        path = self.start().run()
        self.assertEqual(path, os.path.join(self.wt_root, f"PLAN-{P}-99-01"))
        self.assertIn(path, self.worktrees())
        self.assertEqual(_git(path, "symbolic-ref", "--short", "HEAD"), f"{P.lower()}-99-add-the-thing-to")
        self.assertEqual(_git(path, "rev-parse", "HEAD"), _git(self.main, "rev-parse", "origin/master"))
        plan = os.path.join(path, "docs", "plans", f"PLAN-{P}-99-01.md")
        with open(plan) as f:
            text = f.read()
        self.assertIn(f'plan_id: "PLAN-{P}-99-01"', text)
        self.assertIn('status: "in_progress"', text)
        self.assertIn('issue: "#99"', text)
        self.assertIn('- path: "packages/x/a.py"', text)
        self.assertIn(f'- path: "docs/plans/PLAN-{P}-99-01.md"', text)
        self.assertNotIn("packages/domain/src/index.ts", text)
        self.assertIn("- [ ] **Step 1:** Add the thing.", text)
        self.assertEqual(self.registry_plans(), [f"PLAN-{P}-99-01"])
        paths = sorted(e.record.path for e in lock_registry.read_registry(self.main).values())
        self.assertEqual(paths, ["Makefile", f"docs/plans/PLAN-{P}-99-01.md", "packages/x/a.py",
                                 "packages/x/tests/test_a.py"])

    def test_cli_prints_the_path(self):
        out = io.StringIO()
        with redirect_stdout(out), mock.patch.object(agent_start, "fetch_issue_gh", return_value=_issue()), \
                mock.patch.object(agent_start, "DEFAULT_SETUP", []), mock.patch("os.getcwd", return_value=self.main):
            code = agent_start.main(["99"])
        self.assertEqual(code, 0)
        self.assertIn(os.path.join(self.wt_root, f"PLAN-{P}-99-01"), out.getvalue())

    def test_not_ready_creates_nothing(self):
        with self.assertRaises(agent_start.StartError):
            self.start(issue=_issue(labels=("ai-first",))).run()
        self.assertFalse(os.path.exists(self.wt_root))
        self.assertEqual(self.registry_plans(), [])

    def test_setup_runs_in_the_worktree_and_does_not_copy_caches(self):
        os.makedirs(os.path.join(self.main, ".ai", "cache"))
        with open(os.path.join(self.main, ".ai", "cache", "stale.json"), "w") as f:
            f.write("{}")
        marker = "pwd > .ai/cache/setup-ran"
        path = self.start(setup_commands=[["sh", "-c", marker]]).run()
        with open(os.path.join(path, ".ai", "cache", "setup-ran")) as f:
            self.assertEqual(f.read().strip(), path)
        self.assertFalse(os.path.exists(os.path.join(path, ".ai", "cache", "stale.json")))

    def test_setup_changes_to_tracked_files_are_reverted(self):
        path = self.start(setup_commands=[["sh", "-c", "echo changed >> docs/plans/README.md"]]).run()
        self.assertEqual(_git(path, "status", "--porcelain", "--untracked-files=no"), "")

    def test_two_worktrees_have_separate_caches(self):
        first = self.start().run()
        second_issue = agent_start.Issue(number=98, title=f"{P}-98: Other", labels=["ready"],
                                         body="## Scope\n1. Other. — files: `packages/y/b.py`\n")
        second = agent_start.Start(self.main, 98, fetch_issue=lambda n: second_issue, setup_commands=[],
                                   out=io.StringIO()).run()
        a = os.stat(os.path.join(first, ".ai", "cache"))
        b = os.stat(os.path.join(second, ".ai", "cache"))
        self.assertNotEqual((a.st_dev, a.st_ino), (b.st_dev, b.st_ino))

    def test_existing_worktree_path_is_not_touched(self):
        target = os.path.join(self.wt_root, f"PLAN-{P}-99-01")
        os.makedirs(target)
        with open(os.path.join(target, "keep.txt"), "w") as f:
            f.write("mine")
        with self.assertRaises(agent_start.StartError):
            self.start().run()
        self.assertTrue(os.path.exists(os.path.join(target, "keep.txt")))
        self.assertEqual(self.registry_plans(), [])


    def test_start_writes_plan_id_for_the_edit_hook(self):
        """PR 55 review F1: the edit hook reads .ai/cache/plan-id when AI_PLAN_ID is unset."""
        path = self.start().run()
        with open(os.path.join(path, ".ai", "cache", "plan-id"), encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), f"PLAN-{P}-99-01")
        self.assertNotIn(".ai/", _git(path, "status", "--porcelain", "--untracked-files=all"))

    def test_existing_plan_on_master_gets_next_number(self):
        """PR 55 review F3: a second run for the same issue must not overwrite PLAN-<id>-01."""
        seed = os.path.join(self.tmp, "seed")
        with open(os.path.join(seed, "docs", "plans", f"PLAN-{P}-99-01.md"), "w") as f:
            f.write(f'---\nplan_id: "PLAN-{P}-99-01"\nstatus: "failed"\n---\nnotes\n')
        _git(seed, "add", "-A")
        _git(seed, "commit", "-q", "-m", f"{P}-99: First attempt failed")
        _git(seed, "push", "-q", "origin", "master")
        path = self.start().run()
        self.assertEqual(path, os.path.join(self.wt_root, f"PLAN-{P}-99-02"))
        with open(os.path.join(path, "docs", "plans", f"PLAN-{P}-99-01.md")) as f:
            self.assertIn("notes", f.read())
        with open(os.path.join(path, "docs", "plans", f"PLAN-{P}-99-02.md")) as f:
            self.assertIn(f'plan_id: "PLAN-{P}-99-02"', f.read())
        self.assertEqual(self.registry_plans(), [f"PLAN-{P}-99-02"])

    def test_rerun_with_leftover_branch_uses_a_numbered_branch(self):
        """PR 55 re-review R2: the first run's branch is still there; the second run must start."""
        first = self.start().run()
        _git(self.main, "worktree", "remove", "--force", first)
        lock_registry.release(self.main, f"PLAN-{P}-99-01")
        seed = os.path.join(self.tmp, "seed")
        with open(os.path.join(seed, "docs", "plans", f"PLAN-{P}-99-01.md"), "w") as f:
            f.write(f'---\nplan_id: "PLAN-{P}-99-01"\nstatus: "failed"\n---\n')
        _git(seed, "add", "-A")
        _git(seed, "commit", "-q", "-m", f"{P}-99: First attempt failed")
        _git(seed, "push", "-q", "origin", "master")
        second = self.start().run()
        self.assertEqual(second, os.path.join(self.wt_root, f"PLAN-{P}-99-02"))
        self.assertEqual(_git(second, "branch", "--show-current"), f"{P.lower()}-99-add-the-thing-to-02")
        self.assertIn(f"{P.lower()}-99-add-the-thing-to", self.branches())  # the old branch is kept


class StartRollbackTest(RepoTestCase):
    def test_failure_after_each_step_leaves_nothing(self):
        self.assertEqual(len(agent_start.STEPS), 5)
        for step in agent_start.STEPS:
            with self.subTest(step=step):
                original = getattr(agent_start.Start, step)

                def fail_after(self_, _original=original):
                    _original(self_)
                    raise RuntimeError("injected")

                with mock.patch.object(agent_start.Start, step, fail_after):
                    with self.assertRaises(agent_start.StartError):
                        self.start().run()
                self.assertFalse(os.path.exists(os.path.join(self.wt_root, f"PLAN-{P}-99-01")))
                self.assertEqual(self.worktrees(), [self.main])
                self.assertEqual(self.branches(), ["master"])
                self.assertEqual(self.registry_plans(), [])
                self.assertFalse(os.path.exists(os.path.join(self.main, "docs", "plans", f"PLAN-{P}-99-01.md")))

    def test_setup_failure_rolls_back(self):
        with self.assertRaises(agent_start.StartError):
            self.start(setup_commands=[["sh", "-c", "exit 3"]]).run()
        self.assertEqual(self.worktrees(), [self.main])
        self.assertEqual(self.registry_plans(), [])


class FinishTest(RepoTestCase):
    def setUp(self):
        super().setUp()
        self.wt = self.start().run()
        _git(self.wt, "config", "user.email", "t@example.com")
        _git(self.wt, "config", "user.name", "t")
        _git(self.wt, "add", "-A")
        _git(self.wt, "commit", "-q", "-m", f"{P}-99: Add plan")
        _git(self.wt, "push", "-q", "origin", f"HEAD:{P.lower()}-99-add-the-thing-to")

    def finish(self, **kwargs):
        kwargs.setdefault("pr_merged", lambda branch: False)
        return agent_finish.finish(self.main, f"PLAN-{P}-99-01", out=io.StringIO(), **kwargs)

    def plan_status(self):
        with open(os.path.join(self.wt, "docs", "plans", f"PLAN-{P}-99-01.md")) as f:
            return [line for line in f.read().splitlines() if line.startswith("status:")][0]

    def test_dirty_tree_refused(self):
        with open(os.path.join(self.wt, "dirty.txt"), "w") as f:
            f.write("x")
        code = self.finish()
        self.assertNotEqual(code, 0)
        self.assertIn(self.wt, self.worktrees())
        self.assertEqual(self.registry_plans(), [f"PLAN-{P}-99-01"])

    def test_unpushed_refused(self):
        with open(os.path.join(self.wt, "new.txt"), "w") as f:
            f.write("x")
        _git(self.wt, "add", "-A")
        _git(self.wt, "commit", "-q", "-m", f"{P}-99: Unpushed")
        code = self.finish()
        self.assertNotEqual(code, 0)
        self.assertIn(self.wt, self.worktrees())
        self.assertEqual(self.registry_plans(), [f"PLAN-{P}-99-01"])

    def test_unmerged_keeps_worktree_and_releases_locks(self):
        code = self.finish()
        self.assertEqual(code, 0)
        self.assertIn(self.wt, self.worktrees())
        self.assertEqual(self.registry_plans(), [])
        self.assertEqual(self.plan_status(), 'status: "completed"')
        self.assertEqual(_git(self.wt, "status", "--porcelain"), "")
        self.assertEqual(_git(self.wt, "rev-parse", "HEAD"),
                         _git(self.origin, "rev-parse", f"refs/heads/{P.lower()}-99-add-the-thing-to"))

    def test_force_removes_unmerged_worktree(self):
        code = self.finish(force=True, status="failed")
        self.assertEqual(code, 0)
        self.assertNotIn(self.wt, self.worktrees())
        self.assertFalse(os.path.exists(self.wt))
        self.assertEqual(self.registry_plans(), [])
        plan = _git(self.origin, "show", f"refs/heads/{P.lower()}-99-add-the-thing-to:docs/plans/PLAN-{P}-99-01.md")
        self.assertIn('status: "failed"', plan)

    def test_merged_branch_removes_worktree(self):
        code = self.finish(pr_merged=lambda branch: branch == f"{P.lower()}-99-add-the-thing-to")
        self.assertEqual(code, 0)
        self.assertNotIn(self.wt, self.worktrees())

    def test_release_on_merge_keeps_locks_until_merged(self):
        plan = os.path.join(self.wt, "docs", "plans", f"PLAN-{P}-99-01.md")
        with open(plan) as f:
            text = f.read()
        with open(plan, "w") as f:
            f.write(text.replace('status: "in_progress"', 'status: "in_progress"\nrelease_on: "merge"', 1))
        _git(self.wt, "commit", "-q", "-am", f"{P}-99: Release on merge")
        _git(self.wt, "push", "-q", "origin", f"HEAD:{P.lower()}-99-add-the-thing-to")
        self.assertEqual(self.finish(), 0)
        self.assertEqual(self.registry_plans(), [f"PLAN-{P}-99-01"])

    def squash_merge_to_master(self):
        """GitHub squash merge: master gets the branch's tree, the plan still in_progress."""
        seed = os.path.join(self.tmp, "seed")
        _git(seed, "pull", "-q", "origin", "master")
        shutil.copy(os.path.join(self.wt, "docs", "plans", f"PLAN-{P}-99-01.md"),
                    os.path.join(seed, "docs", "plans", f"PLAN-{P}-99-01.md"))
        _git(seed, "add", "-A")
        _git(seed, "commit", "-q", "-m", f"{P}-99: Add the thing (#1)")
        _git(seed, "push", "-q", "origin", "master")

    def test_finish_after_squash_merge_is_not_relocked(self):
        """PR 55 review F5: master keeps the plan in_progress after a squash merge."""
        self.squash_merge_to_master()
        out = io.StringIO()
        code = agent_finish.finish(self.main, f"PLAN-{P}-99-01", out=out, pr_merged=lambda branch: True)
        self.assertEqual(code, 0)
        self.assertEqual(self.registry_plans(), [])
        self.assertIn("master", out.getvalue())
        self.assertIn("in_progress", out.getvalue())
        self.assertEqual(lock_registry.read_done(self.main), {f"PLAN-{P}-99-01"})  # re-review R1
        report = lock_adopt.adopt(self.main)
        self.assertEqual(report.adopted, {})
        self.assertEqual(self.registry_plans(), [])

    def test_adopt_ignores_master_copy_after_branch_is_deleted(self):
        """PR 55 review F5: with the merged branch deleted, only master's stale copy is left."""
        self.squash_merge_to_master()
        agent_finish.finish(self.main, f"PLAN-{P}-99-01", out=io.StringIO(), pr_merged=lambda branch: True)
        _git(self.main, "push", "-q", "origin", f":{P.lower()}-99-add-the-thing-to")
        self.assertEqual(lock_adopt.adopt(self.main).adopted, {})

    def delete_branch_on_origin(self):
        """GitHub auto-delete: the head branch is gone on origin after the merge."""
        _git(self.main, "push", "-q", "origin", f":{P.lower()}-99-add-the-thing-to")

    def test_deleted_branch_merged_into_master_is_cleaned_up(self):
        """Deleted head branch (a): HEAD is on origin/master and the branch was deleted on origin."""
        _git(self.wt, "push", "-q", "origin", "HEAD:refs/heads/master")
        self.delete_branch_on_origin()
        code = self.finish()
        self.assertEqual(code, 0)
        self.assertNotIn(self.wt, self.worktrees())
        self.assertEqual(self.registry_plans(), [])
        self.assertNotIn(f"refs/heads/{P.lower()}-99-add-the-thing-to", _git(self.origin, "for-each-ref"))

    def test_deleted_unmerged_branch_is_refused(self):
        """Deleted head branch (b): the branch was deleted on origin, but nothing was merged."""
        self.delete_branch_on_origin()
        err = io.StringIO()
        with redirect_stderr(err):
            code = self.finish()
        self.assertEqual(code, 1)
        self.assertIn("push it first", err.getvalue())
        self.assertIn(self.wt, self.worktrees())
        self.assertEqual(self.registry_plans(), [f"PLAN-{P}-99-01"])

    def test_deleted_branch_squash_merged_is_cleaned_up(self):
        """Deleted head branch (c): squash merge (HEAD not on master), PR merged, branch deleted on origin."""
        self.squash_merge_to_master()
        self.delete_branch_on_origin()
        code = self.finish(pr_merged=lambda branch: branch == f"{P.lower()}-99-add-the-thing-to")
        self.assertEqual(code, 0)
        self.assertNotIn(self.wt, self.worktrees())
        self.assertEqual(self.registry_plans(), [])
        self.assertNotIn(f"refs/heads/{P.lower()}-99-add-the-thing-to", _git(self.origin, "for-each-ref"))

    def test_unknown_plan_is_usage_error(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = agent_finish.finish(self.main, "PLAN-NOPE-01", out=io.StringIO(), pr_merged=lambda b: False)
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
