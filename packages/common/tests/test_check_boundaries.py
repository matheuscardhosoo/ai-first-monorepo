"""Tests for .ai/scripts/check-boundaries.py (stdlib unittest only)."""

import contextlib
import importlib.util
import io
import os
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "check-boundaries.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_boundaries", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check_boundaries = _load_module()


class CheckBoundariesCommonTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.common = os.path.join(self.root, "packages", "common")
        os.makedirs(self.common)

    def tearDown(self):
        self._tmp.cleanup()

    def exit_code(self, name, line):
        with open(os.path.join(self.common, name), "w", encoding="utf-8") as f:
            f.write(line + "\n")
        with contextlib.redirect_stdout(io.StringIO()):
            return check_boundaries.BoundaryValidator.main(["--root", self.root])

    def test_python_from_apps(self):
        self.assertEqual(self.exit_code("x.py", "from apps.web import y"), 1)

    def test_python_import_packages(self):
        self.assertEqual(self.exit_code("x.py", "import packages.auth"), 1)

    def test_js_import_from_apps(self):
        self.assertEqual(self.exit_code("x.ts", 'import x from "apps/web/y"'), 1)

    def test_path_string_is_not_a_dependency(self):
        self.assertEqual(self.exit_code("x.py", 'PATH = "apps/web/index.ts"'), 0)

    def test_comment_is_not_a_dependency(self):
        self.assertEqual(self.exit_code("x.py", "# see apps/web"), 0)

    def test_other_js_import_forms(self):
        lines = [
            "export * from '@packages/auth';",
            "import 'apps/web/setup';",
            "} from '@apps/web';",
            "const y = require('packages/auth');",
            "const y = await import('apps/web/y');",
        ]
        for line in lines:
            with self.subTest(line=line):
                self.assertEqual(self.exit_code("x.ts", line), 1)

    def test_js_path_string_and_comment_are_not_dependencies(self):
        for line in ['const p = "apps/web/index.ts";', "// require('apps/web')"]:
            with self.subTest(line=line):
                self.assertEqual(self.exit_code("x.ts", line), 0)


if __name__ == "__main__":
    unittest.main()
