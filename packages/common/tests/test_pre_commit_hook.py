"""Tests for .githooks/pre-commit and `make install-hooks` (stdlib unittest only)."""

import os
import shutil
import subprocess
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


if __name__ == "__main__":
    unittest.main()
