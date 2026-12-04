"""Tests for .ai/scripts/sync-mcp-configs.py (stdlib unittest only)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "sync-mcp-configs.py")

SERVERS = {
    "mcpServers": {
        "context-router": {
            "default": True,
            "command": "python3",
            "args": ["a.py"],
            "description": "x",
        },
        "github": {
            "default": False,
            "command": "npx",
            "args": ["-y", "gh"],
            "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": "${GITHUB_TOKEN}"},
            "description": "y",
        },
    }
}


class SyncMcpConfigsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = self._tmp.name
        os.makedirs(os.path.join(self.root, ".ai", "mcp"))
        with open(os.path.join(self.root, ".ai", "mcp", "servers.json"), "w") as f:
            json.dump(SERVERS, f)

    def run_script(self, *args, extra=None):
        env = {k: v for k, v in os.environ.items() if k != "AI_MCP_EXTRA"}
        if extra is not None:
            env["AI_MCP_EXTRA"] = extra
        return subprocess.run(
            [sys.executable, SCRIPT, "--root", self.root, *args],
            capture_output=True, text=True, env=env, check=False,
        )

    def read(self, rel):
        with open(os.path.join(self.root, rel)) as f:
            return f.read()

    def servers_in(self, rel):
        return json.loads(self.read(rel))["mcpServers"]

    def test_default_set(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        for rel in (".mcp.json", ".cursor/mcp.json", ".gemini/settings.json"):
            self.assertEqual(sorted(self.servers_in(rel)), ["context-router"])
        self.assertEqual(
            self.servers_in(".mcp.json")["context-router"],
            {"command": "python3", "args": ["a.py"]},
        )
        self.assertIn("[mcp_servers.context-router]", result.stdout)

    def test_extra_env(self):
        self.run_script(extra="github")
        self.assertEqual(sorted(self.servers_in(".mcp.json")), ["context-router", "github"])

    def test_cursor_env_rewrite(self):
        self.run_script(extra="github")
        cursor = self.servers_in(".cursor/mcp.json")["github"]["env"]
        claude = self.servers_in(".mcp.json")["github"]["env"]
        self.assertEqual(cursor["GITHUB_PERSONAL_ACCESS_TOKEN"], "${env:GITHUB_TOKEN}")
        self.assertEqual(claude["GITHUB_PERSONAL_ACCESS_TOKEN"], "${GITHUB_TOKEN}")

    def test_gemini_preserves_siblings(self):
        os.makedirs(os.path.join(self.root, ".gemini"))
        with open(os.path.join(self.root, ".gemini", "settings.json"), "w") as f:
            json.dump({"theme": "dark", "mcpServers": {"old": {"command": "x"}}}, f)
        self.run_script()
        data = json.loads(self.read(".gemini/settings.json"))
        self.assertEqual(data["theme"], "dark")
        self.assertEqual(sorted(data["mcpServers"]), ["context-router"])

    def test_second_run_identical(self):
        self.run_script()
        first = {r: self.read(r) for r in (".mcp.json", ".cursor/mcp.json", ".gemini/settings.json")}
        self.run_script()
        second = {r: self.read(r) for r in first}
        self.assertEqual(first, second)
        self.assertTrue(all(t.endswith("}\n") for t in first.values()))

    def test_check_detects_hand_edit(self):
        self.assertEqual(self.run_script("--check").returncode, 1)  # files missing
        self.run_script()
        self.assertEqual(self.run_script("--check").returncode, 0)
        with open(os.path.join(self.root, ".mcp.json"), "a") as f:
            f.write(" ")
        result = self.run_script("--check")
        self.assertEqual(result.returncode, 1)
        self.assertIn(".mcp.json", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
