"""Tests for the optional CodeGraph layer (AIF-08): Makefile targets, MCP entry, .gitignore.

The codegraph CLI is never required. Tests either strip it from PATH or put a stub
`codegraph` script first on PATH that records its arguments and prints canned output.
Stdlib unittest only.
"""

import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
MAKEFILE = os.path.join(REPO_ROOT, "Makefile")
SKIP_LINE = "SKIP: codegraph not installed — see docs/code-intelligence.md"

STUB = """#!/bin/sh
echo "$@" >> "$CODEGRAPH_LOG"
if [ "$1" = "affected" ]; then
  cat > "$CODEGRAPH_STDIN"
  if [ -n "$CODEGRAPH_AFFECTED" ]; then printf '%s\\n' $CODEGRAPH_AFFECTED; fi
fi
exit "${CODEGRAPH_EXIT:-0}"
"""


def path_without_codegraph():
    dirs = os.environ.get("PATH", "").split(os.pathsep)
    return os.pathsep.join(d for d in dirs if d and not os.path.exists(os.path.join(d, "codegraph")))


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


class CodeGraphTargetsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "master")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "t")
        with open(os.path.join(self.repo, "a.py"), "w") as f:
            f.write("x = 1\n")
        git(self.repo, "add", "a.py")
        git(self.repo, "commit", "-q", "-m", "base")
        git(self.repo, "switch", "-q", "-c", "feature")
        with open(os.path.join(self.repo, "a.py"), "w") as f:
            f.write("x = 2\n")
        git(self.repo, "commit", "-q", "-am", "change")
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        self.log = os.path.join(self.tmp, "codegraph.log")
        self.stdin_file = os.path.join(self.tmp, "codegraph.stdin")

    def install_stub(self):
        path = os.path.join(self.bin, "codegraph")
        with open(path, "w") as f:
            f.write(STUB)
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)

    def make(self, *targets, with_stub, **env):
        full_env = dict(os.environ)
        full_env.pop("AI_PLAN_ID", None)
        base_path = path_without_codegraph()
        full_env["PATH"] = self.bin + os.pathsep + base_path if with_stub else base_path
        full_env.update(CODEGRAPH_LOG=self.log, CODEGRAPH_STDIN=self.stdin_file, BASE="master")
        full_env.update(env)
        return subprocess.run(
            ["make", "--no-print-directory", "-f", MAKEFILE, "-C", self.repo, *targets],
            env=full_env, capture_output=True, text=True,
        )

    def calls(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [line.strip() for line in f if line.strip()]

    def test_targets_skip_without_codegraph(self):
        result = self.make("code-index", "affected", "cycles", with_stub=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count(SKIP_LINE), 3, result.stdout)

    def test_test_affected_skips_without_codegraph(self):
        result = self.make("test-affected", with_stub=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(SKIP_LINE, result.stdout)

    def test_code_index_init_then_sync(self):
        self.install_stub()
        first = self.make("code-index", with_stub=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        os.makedirs(os.path.join(self.repo, ".codegraph"))
        second = self.make("code-index", with_stub=True)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(self.calls(), ["init", "sync"])

    def test_affected_pipes_diff(self):
        self.install_stub()
        result = self.make("affected", with_stub=True, CODEGRAPH_AFFECTED="tests/test_a.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), ["affected --stdin --quiet"])
        with open(self.stdin_file) as f:
            self.assertEqual(f.read().split(), ["a.py"])
        self.assertIn("tests/test_a.py", result.stdout)

    def test_test_affected_runs_listed_tests(self):
        self.install_stub()
        os.makedirs(os.path.join(self.repo, "tests"))
        with open(os.path.join(self.repo, "tests", "test_marker.py"), "w") as f:
            f.write("def test_marker():\n    assert True\n")
        result = self.make(
            "test-affected", with_stub=True, CODEGRAPH_AFFECTED="a.py tests/test_marker.py README.md"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("1 passed", result.stdout)

    def test_test_affected_failure_propagates(self):
        self.install_stub()
        os.makedirs(os.path.join(self.repo, "tests"))
        with open(os.path.join(self.repo, "tests", "test_red.py"), "w") as f:
            f.write("def test_red():\n    assert False\n")
        result = self.make("test-affected", with_stub=True, CODEGRAPH_AFFECTED="tests/test_red.py")
        self.assertNotEqual(result.returncode, 0)

    def test_test_affected_empty_list(self):
        self.install_stub()
        result = self.make("test-affected", with_stub=True, CODEGRAPH_AFFECTED="a.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("no affected Python test files", result.stdout)

    def test_cycles_exit_code(self):
        self.install_stub()
        os.makedirs(os.path.join(self.repo, ".codegraph"))
        ok = self.make("cycles", with_stub=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        bad = self.make("cycles", with_stub=True, CODEGRAPH_EXIT="1")
        self.assertNotEqual(bad.returncode, 0)
        self.assertEqual(self.calls(), ["cycles", "cycles"])


    def test_cycles_skips_without_an_index(self):
        """PR 55 review F7: codegraph installed but no .codegraph/ index must not turn verify red."""
        self.install_stub()
        result = self.make("cycles", with_stub=True, CODEGRAPH_EXIT="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SKIP", result.stdout + result.stderr)
        self.assertEqual(self.calls(), [])


class CodeGraphWiringTest(unittest.TestCase):
    def test_verify_runs_cycles(self):
        result = subprocess.run(
            ["make", "-n", "-p", "-f", MAKEFILE, "verify"], cwd=REPO_ROOT, capture_output=True, text=True
        )
        verify_line = next(line for line in result.stdout.splitlines() if line.startswith("verify:"))
        self.assertIn(" cycles", verify_line)

    def test_servers_json_codegraph_entry(self):
        with open(os.path.join(REPO_ROOT, ".ai", "mcp", "servers.json")) as f:
            entry = json.load(f)["mcpServers"]["codegraph"]
        self.assertIs(entry["default"], False)
        self.assertEqual(entry["command"], "codegraph")
        self.assertEqual(entry["args"], ["serve", "--mcp", "--no-telemetry"])

    def test_codegraph_dir_ignored(self):
        result = subprocess.run(
            ["git", "check-ignore", ".codegraph"], cwd=REPO_ROOT, capture_output=True, text=True
        )
        self.assertEqual(result.stdout.strip(), ".codegraph")


if __name__ == "__main__":
    unittest.main()
