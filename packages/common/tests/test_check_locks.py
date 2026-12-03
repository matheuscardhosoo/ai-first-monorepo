"""Tests for .ai/scripts/check-locks.py (stdlib unittest only)."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "check-locks.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_locks", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check_locks = _load_module()


def _plan(status, items):
    lines = [
        "---",
        'plan_id: "PLAN-TEST-01"',
        f'status: "{status}" # pending | in_progress | completed',
        'agent_id: "test-agent"',
        "locked_files:",
    ]
    lines.extend(items)
    lines.extend(["---", "", "# Plan body", "- a list item: with a colon"])
    return "\n".join(lines) + "\n"


def _dict_item(path):
    return [
        f'  - path: "{path}"',
        '    mode: "exclusive" # exclusive | shared-read',
        '    acquired_at: "2026-12-03T00:00:00Z"',
    ]


class CheckLocksTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.plans = os.path.join(self.root, "docs", "plans")
        os.makedirs(self.plans)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, content):
        with open(os.path.join(self.plans, name), "w", encoding="utf-8") as f:
            f.write(content)

    def run_check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_locks.LockValidator.main(["--root", self.root])
        return code, json.loads(out.getvalue())

    def test_collision_exits_1(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("Makefile")))
        self.write("PLAN-B-01.md", _plan("in_progress", _dict_item("Makefile")))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(len(payload["violations"]), 1)
        self.assertEqual(payload["violations"][0]["file"], "Makefile")

    def test_completed_plan_ignored(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("Makefile")))
        self.write("PLAN-B-01.md", _plan("completed", _dict_item("Makefile")))
        code, payload = self.run_check()
        self.assertEqual(code, 0)
        self.assertEqual(payload["violations"], [])
        self.assertEqual(payload["metadata"]["active_locks"], ["Makefile"])

    def test_dict_and_string_items_collide(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("apps/web/index.ts")))
        self.write("PLAN-B-01.md", _plan("in_progress", ['  - "apps/web/index.ts"', "  - apps/web/other.ts"]))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["apps/web/index.ts"])
        self.assertEqual(
            payload["metadata"]["active_locks"], ["apps/web/index.ts", "apps/web/other.ts"]
        )

    def test_malformed_frontmatter_is_violation(self):
        self.write("PLAN-A-01.md", "---\nstatus: \"in_progress\"\nlocked_files:\n  this is not a list item\n---\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(payload["violations"][0]["rule"], "Plan frontmatter must be parseable")

    def test_missing_frontmatter_is_violation(self):
        self.write("PLAN-A-01.md", "# No frontmatter here\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(payload["violations"][0]["rule"], "Plan frontmatter must be parseable")

    def test_readme_is_not_a_plan(self):
        self.write("README.md", "# Plans\n\nThis folder holds plans.\n")
        code, _ = self.run_check()
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
