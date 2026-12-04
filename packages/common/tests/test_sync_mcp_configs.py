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
            "args": ["${REPO_ROOT}/a.py"],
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


TRACKED = (".mcp.json", ".cursor/mcp.json", ".gemini/settings.json")


class SyncMcpConfigsTest(unittest.TestCase):
    def write_servers(self, data):
        with open(os.path.join(self.root, ".ai", "mcp", "servers.json"), "w") as f:
            json.dump(data, f)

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

    def test_extra_env_prints_local_setup(self):
        self.run_script()
        before = {r: self.read(r) for r in TRACKED}
        result = self.run_script(extra="github")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({r: self.read(r) for r in TRACKED}, before)
        self.assertIn("claude mcp add --scope local", result.stdout)
        self.assertIn("[mcp_servers.github]", result.stdout)

    def test_check_ignores_extra_env(self):
        self.run_script()
        result = self.run_script("--check", extra="github")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_cursor_env_rewrite(self):
        data = json.loads(json.dumps(SERVERS))
        data["mcpServers"]["github"]["default"] = True
        self.write_servers(data)
        self.run_script()
        cursor = self.servers_in(".cursor/mcp.json")["github"]["env"]
        claude = self.servers_in(".mcp.json")["github"]["env"]
        self.assertEqual(cursor["GITHUB_PERSONAL_ACCESS_TOKEN"], "${env:GITHUB_TOKEN}")
        self.assertEqual(claude["GITHUB_PERSONAL_ACCESS_TOKEN"], "${GITHUB_TOKEN}")

    def test_repo_root_placeholder_per_client(self):
        result = self.run_script()
        self.assertEqual(self.servers_in(".mcp.json")["context-router"]["args"], ["a.py"])
        self.assertEqual(self.servers_in(".gemini/settings.json")["context-router"]["args"], ["a.py"])
        self.assertEqual(
            self.servers_in(".cursor/mcp.json")["context-router"]["args"],
            ["${workspaceFolder}/a.py"],
        )
        root = os.path.realpath(self.root)
        self.assertIn(f"args = {json.dumps([os.path.join(root, 'a.py')])}", result.stdout)
        self.assertIn(f"cwd = {json.dumps(root)}", result.stdout)

    def test_codex_block_has_env_table(self):
        result = self.run_script(extra="github")
        self.assertIn("[mcp_servers.github.env]", result.stdout)
        self.assertIn('GITHUB_PERSONAL_ACCESS_TOKEN = "${GITHUB_TOKEN}"', result.stdout)

    def test_url_server_without_command(self):
        data = json.loads(json.dumps(SERVERS))
        data["mcpServers"]["remote"] = {"default": True, "url": "https://example.test/mcp"}
        self.write_servers(data)
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.servers_in(".mcp.json")["remote"], {"url": "https://example.test/mcp"})
        self.assertIn('url = "https://example.test/mcp"', result.stdout)

    def test_invalid_gemini_settings_fails_cleanly(self):
        os.makedirs(os.path.join(self.root, ".gemini"))
        with open(os.path.join(self.root, ".gemini", "settings.json"), "w") as f:
            f.write("{bad json,")
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(".gemini/settings.json", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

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
