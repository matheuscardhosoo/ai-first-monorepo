"""Tests for .githooks/pre-commit and `make install-hooks` (stdlib unittest only)."""

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
HOOK = os.path.join(REPO_ROOT, ".githooks", "pre-commit")
MAKEFILE = os.path.join(REPO_ROOT, "Makefile")

# Stand-in targets: cheap and observable.
FAKE_MAKEFILE = (
    "check-locks:\n\t@true\n"
    "index-context:\n\t@cp AGENTS.md INDEX.json && cp AGENTS.md MAP.md\n"
    "eval-gate:\n\t@true\n"
)


def _load_registry():  # type: ignore[no-untyped-def]
    path = os.path.join(REPO_ROOT, ".ai", "scripts", "lock_registry.py")
    spec = importlib.util.spec_from_file_location("lock_registry", path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.modules["lock_registry"] = module
    spec.loader.exec_module(module)
    return module


def _git(cwd: str, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                          env=env, timeout=30, check=False)


class PreCommitHookTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = self._tmp.name
        _git(self.root, "init", "-q")

    def write(self, name: str, text: str) -> None:
        with open(os.path.join(self.root, name), "w", encoding="utf-8") as f:
            f.write(text)

    def test_install_hooks_points_at_executable_hook(self) -> None:
        result = subprocess.run(["make", "-s", "-f", MAKEFILE, "install-hooks"], cwd=self.root,
                                capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        hooks_path = _git(self.root, "config", "core.hooksPath").stdout.strip()
        hook = os.path.join(REPO_ROOT, hooks_path, "pre-commit")
        self.assertTrue(os.access(hook, os.X_OK), f"{hook} is not an executable hook")

    def _repo_with_hook(self) -> None:
        os.makedirs(os.path.join(self.root, ".githooks"))
        shutil.copy2(HOOK, os.path.join(self.root, ".githooks", "pre-commit"))
        _git(self.root, "config", "core.hooksPath", ".githooks")
        self.write("Makefile", FAKE_MAKEFILE)
        self.write("AGENTS.md", "one\n")
        _git(self.root, "add", "-A")
        self.assertEqual(_git(self.root, "commit", "-q", "--no-verify", "-m", "init").returncode, 0)

    def test_staged_agents_md_reindexes(self) -> None:
        self._repo_with_hook()
        self.write("AGENTS.md", "two\n")
        _git(self.root, "add", "AGENTS.md")
        result = _git(self.root, "commit", "-q", "-m", "change")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(_git(self.root, "show", "HEAD:INDEX.json").stdout, "two\n")

    def test_partially_staged_agents_md_is_rejected(self) -> None:
        self._repo_with_hook()
        self.write("AGENTS.md", "two\n")
        _git(self.root, "add", "AGENTS.md")
        self.write("AGENTS.md", "three\n")
        result = _git(self.root, "commit", "-q", "-m", "change")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unstaged", result.stdout + result.stderr)


class PreCommitLockWarningTest(unittest.TestCase):
    """A staged path locked by another plan warns; the commit still succeeds (SPEC-AIF-12 F6)."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = self._tmp.name
        origin = os.path.join(tmp, "origin.git")
        _git(tmp, "init", "-q", "--bare", origin)
        self.root = os.path.join(tmp, "root")
        other = os.path.join(tmp, "other")
        _git(tmp, "clone", "-q", origin, self.root)
        _git(tmp, "clone", "-q", origin, other)
        scripts = os.path.join(self.root, ".ai", "scripts")
        os.makedirs(scripts)
        shutil.copy2(os.path.join(REPO_ROOT, ".ai", "scripts", "lock_registry.py"), scripts)
        os.makedirs(os.path.join(self.root, ".githooks"))
        shutil.copy2(HOOK, os.path.join(self.root, ".githooks", "pre-commit"))
        _git(self.root, "config", "core.hooksPath", ".githooks")
        with open(os.path.join(self.root, "Makefile"), "w", encoding="utf-8") as f:
            f.write(FAKE_MAKEFILE)
        _git(self.root, "add", "-A")
        self.assertEqual(_git(self.root, "commit", "-q", "--no-verify", "-m", "init").returncode, 0)
        _load_registry().acquire(other, "PLAN-OTHER-01", ["packages/x/a.py"], branch="other")

    def stage(self, rel: str) -> None:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("x\n")
        _git(self.root, "add", rel)

    def test_staged_path_locked_by_other_plan_warns(self) -> None:
        self.stage("packages/x/a.py")
        result = _git(self.root, "commit", "-q", "-m", "change")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("warning", output)
        self.assertIn("packages/x/a.py", output)
        self.assertIn("PLAN-OTHER-01", output)

    def test_free_staged_path_has_no_lock_warning(self) -> None:
        self.stage("packages/x/b.py")
        result = _git(self.root, "commit", "-q", "-m", "change")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertNotIn("PLAN-OTHER-01", output)

    def test_lock_held_for_this_branch_is_own(self) -> None:
        branch = _git(self.root, "symbolic-ref", "--short", "HEAD").stdout.strip()
        _load_registry().acquire(self.root, "PLAN-MINE-01", ["packages/x/mine.py"], branch=branch)
        self.stage("packages/x/mine.py")
        result = _git(self.root, "commit", "-q", "-m", "change")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertNotIn("PLAN-MINE-01", output)

    def test_unreachable_registry_does_not_block(self) -> None:
        _git(self.root, "remote", "set-url", "origin", os.path.join(self._tmp.name, "missing.git"))
        self.stage("packages/x/a.py")
        result = _git(self.root, "commit", "-q", "-m", "change")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
