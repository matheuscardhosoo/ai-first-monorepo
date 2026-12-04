"""Tests for .ai/scripts/check-docs.py (stdlib unittest only)."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "check-docs.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_docs", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check_docs = _load_module()

MAKEFILE = (
    ".PHONY: help\n"
    "help: ## Show help\n"
    "\t@echo help\n"
    "verify: lint ## Run every gate\n"
    "\t@echo ok\n"
    "lint: ## Lint\n"
    "\t@true\n"
    "internal:\n"
    "\t@true\n"
)

REFERENCE = (
    "# Reference\n\n"
    "| Command | What |\n|---|---|\n"
    "| `make help` | help |\n| `make verify` | gates |\n| `make lint` | lint |\n\n"
    "Skills: `discovery`. Agents: `gatekeeper`.\n"
)


class CheckDocsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.write("AGENTS.md", "# Root\n")
        self.write("Makefile", MAKEFILE)
        self.write("docs/_config.yml", "title: Test\nrepository: owner/repo\n")
        self.write(".ai/skills/discovery/SKILL.md", "---\nname: discovery\n---\n")
        self.write(".claude/agents/gatekeeper.md", "---\nname: gatekeeper\n---\n")
        self.write("docs/guide/reference.md", REFERENCE)
        self.write("docs/index.md", "# Home\n\nSee [the reference](guide/reference.md).\n")
        self.write("README.md", "# Repo\n\nRun `make verify`.\n\n```bash\nmake lint\n```\n")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_docs.DocsValidator.main(["--root", self.root])
        return code, json.loads(out.getvalue())

    def assert_fails_on(self, payload, file, needle):
        hits = [v for v in payload["violations"] if v["file"] == file and needle in v.get("message", "")]
        self.assertTrue(hits, f"no violation in {file} mentioning {needle!r}: {payload['violations']}")

    def test_clean_guide_passes(self):
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])
        self.assertEqual(payload["status"], "PASS")

    def test_unknown_make_target(self):
        self.write("README.md", "# Repo\n\nRun `make deploy-all` to ship.\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "README.md", "deploy-all")
        self.assertEqual(payload["violations"][0]["line"], 3)

    def test_unknown_make_target_in_fenced_block(self):
        self.write("docs/guide/extra.md", "# Extra\n\n```bash\nmake verify\nmake nope\n```\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/guide/extra.md", "nope")

    def test_prose_make_is_ignored(self):
        self.write("README.md", "# Repo\n\nMake sure you make sense of it.\n")
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    def test_target_without_help_is_known(self):
        self.write("README.md", "# Repo\n\n`make internal`\n")
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    def test_broken_relative_link(self):
        self.write("docs/index.md", "# Home\n\nSee [gone](guide/missing.md).\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/index.md", "guide/missing.md")

    def test_relative_link_with_anchor_resolves(self):
        self.write("docs/index.md", "# Home\n\nSee [it](guide/reference.md#reference) and [top](#home).\n")
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    def test_external_links_are_ignored(self):
        self.write("README.md", "# Repo\n\n[x](https://example.com/a) [y](mailto:a@b.c)\n")
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    def test_broken_repo_link(self):
        self.write("docs/index.md", "# Home\n\n[x](https://github.com/owner/repo/blob/master/nope.md)\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/index.md", "nope.md")

    def test_valid_repo_link_passes(self):
        self.write(
            "docs/index.md",
            "# Home\n\n[m](https://github.com/owner/repo/blob/master/Makefile) "
            "[s](https://github.com/owner/repo/tree/master/.ai/skills)\n",
        )
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    def test_other_repo_link_is_ignored(self):
        self.write("docs/index.md", "# Home\n\n[x](https://github.com/other/repo/blob/master/nope.md)\n")
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    def test_reference_must_cover_make_targets(self):
        self.write("Makefile", MAKEFILE + "release: ## Cut a release\n\t@true\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/guide/reference.md", "release")

    def test_reference_must_cover_skills(self):
        self.write(".ai/skills/shape/SKILL.md", "---\nname: shape\n---\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/guide/reference.md", "shape")

    def test_reference_must_cover_agents(self):
        self.write(".claude/agents/evaluator.md", "---\nname: evaluator\n---\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/guide/reference.md", "evaluator")

    def test_missing_reference_fails(self):
        os.remove(os.path.join(self.root, "docs/guide/reference.md"))
        os.remove(os.path.join(self.root, "docs/index.md"))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/guide/reference.md", "does not exist")

    def test_missing_readme_fails(self):
        os.remove(os.path.join(self.root, "README.md"))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "README.md", "does not exist")


    # Finding 1: links from docs/ must stay inside docs/ (the Pages source).
    def test_docs_link_outside_docs_fails(self):
        self.write("docs/guide/extra.md", "# Extra\n\nSee [make](../../Makefile).\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/guide/extra.md", "../../Makefile")
        hit = [v for v in payload["violations"] if v["file"] == "docs/guide/extra.md"][0]
        self.assertIn("https://github.com/owner/repo/blob/master/Makefile", hit["fix"])

    def test_readme_may_link_outside_docs(self):
        self.write("README.md", "# Repo\n\nSee [make](Makefile) and [home](docs/index.md).\n")
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    # Finding 2: absolute, escaping, titled and encoded links.
    def test_absolute_link_fails(self):
        self.write("docs/guide/extra.md", "# Extra\n\n[x](/etc/hosts)\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/guide/extra.md", "absolute path")

    def test_link_escaping_repo_fails(self):
        self.write("README.md", "# Repo\n\n[x](../../../../../../../etc/hosts)\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "README.md", "etc/hosts")

    def test_link_with_title_is_checked(self):
        self.write("docs/index.md", '# Home\n\nSee [gone](guide/missing.md "Missing page").\n')
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/index.md", "guide/missing.md")

    def test_link_with_title_to_real_file_passes(self):
        self.write("docs/index.md", '# Home\n\nSee [ref](guide/reference.md "Reference").\n')
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    def test_percent_encoded_link_resolves(self):
        self.write("docs/guide/my page.md", "# Page\n")
        self.write("docs/index.md", "# Home\n\nSee [p](guide/my%20page.md).\n")
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    # Finding 3: make calls with flags or variables before the target.
    def test_make_with_variable_before_target(self):
        self.write("README.md", "# Repo\n\n`make DOMAIN=packages/x nope`\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "README.md", "nope")

    def test_make_with_flag_before_target(self):
        self.write("README.md", "# Repo\n\n```bash\nmake -s -k nope\n```\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "README.md", "nope")

    def test_make_with_known_target_after_variable_passes(self):
        self.write("README.md", "# Repo\n\n`make STRICT=1 lint`\n")
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    def test_make_dash_c_is_skipped(self):
        self.write("README.md", "# Repo\n\n`make -C other/dir build-thing`\n")
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    # Finding 4: Liquid outside the allow-listed status page breaks the Pages build.
    def test_liquid_in_docs_fails(self):
        self.write("docs/specs/SPEC-1.md", "# Spec\n\n```yaml\nrun: echo ${{ github.sha }}\n```\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/specs/SPEC-1.md", "Liquid")

    def test_liquid_tag_in_docs_fails(self):
        self.write("docs/guide/extra.md", "# Extra\n\n{% include x.html %}\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assert_fails_on(payload, "docs/guide/extra.md", "Liquid")

    def test_liquid_in_status_page_allowed(self):
        self.write("docs/guide/status.md", "# Status\n\n{% for p in site.pages %}{{ p.title }}{% endfor %}\n")
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

    def test_liquid_outside_docs_is_ignored(self):
        self.write("README.md", "# Repo\n\nCI uses `${{ github.sha }}`.\n")
        code, payload = self.run_check()
        self.assertEqual(code, 0, payload["violations"])

if __name__ == "__main__":
    unittest.main()
