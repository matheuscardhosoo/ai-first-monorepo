"""Tests for .ai/scripts/check-agent-docs.py (stdlib unittest only)."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "check-agent-docs.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_agent_docs", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check_agent_docs = _load_module()


class CheckAgentDocsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.write("AGENTS.md", "# Spec\n\n## 1. Topology\n\ntext\n")
        self.write("CLAUDE.md", "# CLAUDE.md\n\n@AGENTS.md\n")
        self.write("GEMINI.md", "# GEMINI.md\n\n@./AGENTS.md\n")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, text):
        with open(os.path.join(self.root, name), "w", encoding="utf-8") as f:
            f.write(text)

    def run_check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_agent_docs.AgentDocsValidator.main(["--root", self.root])
        return code, json.loads(out.getvalue())["violations"]

    def assert_single_violation(self, file):
        code, violations = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in violations], [file])
        return violations[0]

    def test_thin_wrappers_pass(self):
        self.assertEqual(self.run_check(), (0, []))

    def test_claude_without_import_line(self):
        self.write("CLAUDE.md", "# CLAUDE.md\n\nSee @AGENTS.md for rules.\n")
        self.assert_single_violation("CLAUDE.md")

    def test_gemini_without_import_line(self):
        self.write("GEMINI.md", "# GEMINI.md\n\n@AGENTS.md\n")
        self.assert_single_violation("GEMINI.md")

    def test_missing_wrapper(self):
        os.remove(os.path.join(self.root, "GEMINI.md"))
        self.assert_single_violation("GEMINI.md")

    def test_size_limit_is_1500_bytes(self):
        base = "@AGENTS.md\n"
        self.write("CLAUDE.md", base + "x" * (1500 - len(base)))
        self.assertEqual(self.run_check(), (0, []))
        self.write("CLAUDE.md", base + "x" * (1501 - len(base)))
        self.assert_single_violation("CLAUDE.md")

    def test_oversized_gemini(self):
        self.write("GEMINI.md", "@./AGENTS.md\n" + "x" * 1500)
        self.assert_single_violation("GEMINI.md")

    def test_cursorrules_exists(self):
        self.write(".cursorrules", "rules\n")
        self.assert_single_violation(".cursorrules")

    def test_guidelines_exists(self):
        self.write("guidelines.md", "rules\n")
        self.assert_single_violation("guidelines.md")

    def test_duplicated_heading_is_named(self):
        for name, line in (("CLAUDE.md", "@AGENTS.md"), ("GEMINI.md", "@./AGENTS.md")):
            with self.subTest(name=name):
                self.setUp()
                self.write(name, line + "\n## 1. Topology\n")
                violation = self.assert_single_violation(name)
                self.assertIn("## 1. Topology", violation["message"])

    def test_missing_agents_md(self):
        os.remove(os.path.join(self.root, "AGENTS.md"))
        self.assert_single_violation("AGENTS.md")

    def make_dir(self, name):
        os.makedirs(os.path.join(self.root, name), exist_ok=True)

    def link_skills(self):
        self.make_dir(".ai/skills")
        self.make_dir(".claude")
        link = os.path.join(self.root, ".claude", "skills")
        if not os.path.lexists(link):
            os.symlink("../.ai/skills", link)

    def write_skill(self, folder, name=None, description="Does a thing. Use when needed."):
        self.link_skills()
        self.make_dir(f".ai/skills/{folder}")
        lines = ["---"]
        if name is not None:
            lines.append(f"name: {name}")
        if description is not None:
            lines.append(f"description: {description}")
        lines += ["---", "", "# Body", ""]
        self.write(f".ai/skills/{folder}/SKILL.md", "\n".join(lines))

    def write_agent(self, file, name="qa", description="Tests things.", model="haiku"):
        self.make_dir(".claude/agents")
        lines = ["---"]
        for key, value in (("name", name), ("description", description), ("model", model)):
            if value is not None:
                lines.append(f"{key}: {value}")
        lines += ["---", "", "Body", ""]
        self.write(f".claude/agents/{file}", "\n".join(lines))

    def test_valid_skill_and_agent_pass(self):
        self.write_skill("alpha", name="alpha")
        self.write_agent("qa.md")
        self.assertEqual(self.run_check(), (0, []))

    def test_skill_name_differs_from_folder(self):
        self.write_skill("alpha", name="beta")
        self.assert_single_violation(".ai/skills/alpha/SKILL.md")

    def test_skill_without_frontmatter(self):
        self.link_skills()
        self.make_dir(".ai/skills/alpha")
        self.write(".ai/skills/alpha/SKILL.md", "# Alpha\n")
        self.assert_single_violation(".ai/skills/alpha/SKILL.md")

    def test_skill_without_name(self):
        self.write_skill("alpha", name=None)
        self.assert_single_violation(".ai/skills/alpha/SKILL.md")

    def test_skill_without_description(self):
        self.write_skill("alpha", name="alpha", description=None)
        self.assert_single_violation(".ai/skills/alpha/SKILL.md")

    def test_skill_description_limit_is_1024_chars(self):
        self.write_skill("alpha", name="alpha", description="x" * 1024)
        self.assertEqual(self.run_check(), (0, []))
        self.write_skill("alpha", name="alpha", description="x" * 1025)
        self.assert_single_violation(".ai/skills/alpha/SKILL.md")

    def test_skill_folder_without_skill_md(self):
        self.link_skills()
        self.make_dir(".ai/skills/alpha")
        self.assert_single_violation(".ai/skills/alpha/SKILL.md")

    def test_loose_skill_markdown_file(self):
        self.link_skills()
        self.write(".ai/skills/legacy-old.md", "# Old\n")
        self.assert_single_violation(".ai/skills/legacy-old.md")

    def test_skills_docs_are_allowed(self):
        self.make_dir(".ai/skills")
        self.write(".ai/skills/CONVENTIONS.md", "# Conventions\n")
        self.write(".ai/skills/GITHUB.md", "# GitHub\n")
        self.make_dir(".claude")
        os.symlink("../.ai/skills", os.path.join(self.root, ".claude", "skills"))
        self.assertEqual(self.run_check(), (0, []))

    def test_agent_without_model(self):
        self.write_agent("qa.md", model=None)
        violation = self.assert_single_violation(".claude/agents/qa.md")
        self.assertIn("model", violation["message"])

    def test_agent_without_name(self):
        self.write_agent("qa.md", name=None)
        self.assert_single_violation(".claude/agents/qa.md")

    def test_agent_without_description(self):
        self.write_agent("qa.md", description=None)
        self.assert_single_violation(".claude/agents/qa.md")

    def test_claude_skills_symlink_must_point_to_ai_skills(self):
        self.make_dir(".ai/skills")
        self.make_dir(".claude")
        os.symlink("../.ai/skills", os.path.join(self.root, ".claude", "skills"))
        self.assertEqual(self.run_check(), (0, []))
        os.remove(os.path.join(self.root, ".claude", "skills"))
        os.symlink("../elsewhere", os.path.join(self.root, ".claude", "skills"))
        self.assert_single_violation(".claude/skills")

    def test_claude_skills_missing_when_ai_skills_exists(self):
        self.make_dir(".ai/skills")
        self.assert_single_violation(".claude/skills")

    def test_quoted_skill_values_are_unquoted(self):
        self.write_skill("alpha", name='"alpha"', description="'Does a thing.'")
        self.assertEqual(self.run_check(), (0, []))

    def test_skill_block_scalar_description_is_rejected(self):
        self.write_skill("alpha", name="alpha", description=">-\n  " + "x" * 2000)
        violation = self.assert_single_violation(".ai/skills/alpha/SKILL.md")
        self.assertIn("block scalar", violation["message"])

    def test_skill_with_utf8_bom_passes(self):
        self.link_skills()
        self.make_dir(".ai/skills/alpha")
        self.write(".ai/skills/alpha/SKILL.md", "\ufeff---\nname: alpha\ndescription: Does a thing.\n---\n")
        self.assertEqual(self.run_check(), (0, []))

    def test_agent_with_unknown_model(self):
        self.write_agent("qa.md", model="hiaku")
        violation = self.assert_single_violation(".claude/agents/qa.md")
        self.assertIn("hiaku", violation["message"])

    def test_agent_accepts_known_models(self):
        for model in ("opus", "sonnet", "haiku", "inherit", "claude-sonnet-5-5"):
            with self.subTest(model=model):
                self.write_agent("qa.md", model=model)
                self.assertEqual(self.run_check(), (0, []))

    def test_agent_name_must_equal_file_stem(self):
        self.write_agent("qa.md", name="tester")
        violation = self.assert_single_violation(".claude/agents/qa.md")
        self.assertIn("tester", violation["message"])


if __name__ == "__main__":
    unittest.main()
