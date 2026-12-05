import os
import unittest
from unittest import mock
from context_router.mcp_server import MCPServer, SERVER_INSTRUCTIONS


class TestMCPServer(unittest.TestCase):
    def setUp(self):
        self.server = MCPServer()

    def test_initialize(self):
        req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {},
        }
        resp = self.server.handle_request(req)
        self.assertEqual(resp["id"], 1)
        self.assertEqual(resp["result"]["serverInfo"]["name"], "context-router")
        self.assertIn("tools", resp["result"]["capabilities"])

    def test_tools_list(self):
        req = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        }
        resp = self.server.handle_request(req)
        tools = resp["result"]["tools"]
        tool_names = [t["name"] for t in tools]
        self.assertEqual(tool_names, ["search_context", "get_domain_context"])

    def test_tools_list_all(self):
        with mock.patch.dict(os.environ, {"CONTEXT_ROUTER_TOOLS": "all"}):
            server = MCPServer()
        resp = server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(len(resp["result"]["tools"]), 6)

    def test_initialize_instructions(self):
        resp = self.server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        instructions = resp["result"]["instructions"]
        self.assertEqual(instructions, SERVER_INSTRUCTIONS)
        self.assertLessEqual(len(instructions), 700)
        self.assertIn("search_context", instructions)
        self.assertIn("MAP.md", instructions)

    def _call(self, name, arguments):
        return self.server.handle_request(
            {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        )["result"]

    def test_unknown_domain_success_shaped(self):
        result = self._call("get_domain_context", {"domain": "packages/nope"})
        self.assertNotIn("isError", result)
        text = result["content"][0]["text"]
        self.assertIn('No domain matched "packages/nope"', text)
        self.assertIn("packages/context-router", text)
        self.assertIn("get_domain_context", text)

    def test_empty_intent_success_shaped(self):
        result = self._call("search_context", {"intent": "  "})
        self.assertNotIn("isError", result)
        self.assertIn("intent", result["content"][0]["text"])

    def test_search_unknown_domain_success_shaped(self):
        result = self._call("search_context", {"intent": "auth middleware", "domain": "packages/nope"})
        self.assertNotIn("isError", result)
        self.assertIn('No domain matched "packages/nope"', result["content"][0]["text"])

    def test_zero_results_success_shaped(self):
        empty = {"results": [], "synthesized_context": ""}
        with mock.patch("context_router.mcp_server.search_context", return_value=empty):
            result = self._call("search_context", {"intent": "zzz"})
        self.assertNotIn("isError", result)
        text = result["content"][0]["text"]
        self.assertIn('No rule section matched "zzz"', text)
        self.assertIn("MAP.md", text)

    def test_exception_is_error(self):
        with mock.patch("context_router.mcp_server.search_context", side_effect=RuntimeError("boom")):
            result = self._call("search_context", {"intent": "auth"})
        self.assertTrue(result["isError"])
        self.assertIn("Retry once; if it fails again, fall back to MAP.md.", result["content"][0]["text"])

    def test_tools_call_search(self):
        req = {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "search_context",
                "arguments": {
                    "intent": "Implement auth middleware",
                    "top_k": 2,
                },
            },
        }
        resp = self.server.handle_request(req)
        self.assertEqual(resp["id"], 3)
        content = resp["result"]["content"]
        self.assertEqual(content[0]["type"], "text")
        self.assertIn("packages/auth", content[0]["text"])

    def test_tools_call_get_domain(self):
        req = {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "get_domain_context",
                "arguments": {"domain": "packages/context-router"},
            },
        }
        resp = self.server.handle_request(req)
        content = resp["result"]["content"]
        self.assertIn("Context Router Domain Specification", content[0]["text"])


if __name__ == "__main__":
    unittest.main()
