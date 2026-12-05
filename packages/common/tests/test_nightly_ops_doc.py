"""Doc tests for the nightly run (SPEC-003 slice S5, @B-003-1, @B-003-12).

Reads `docs/ops/nightly.md` (the scheduled-task instruction) and
`.ai/skills/nightly-run/SKILL.md` (the orchestrator). stdlib unittest only.
"""

import os
import re
import unittest
from typing import Optional

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OPS_DOC = os.path.join(REPO_ROOT, "docs", "ops", "nightly.md")
SKILL = os.path.join(REPO_ROOT, ".ai", "skills", "nightly-run", "SKILL.md")
INSTRUCTION_HEADING = "## Scheduled-task instruction"
MAX_WORDS = 120


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def instruction_block(text: str) -> Optional[str]:
    """Return the first fenced block under the `## Scheduled-task instruction` heading."""
    start = text.find(INSTRUCTION_HEADING)
    if start < 0:
        return None
    section = text[start + len(INSTRUCTION_HEADING):]
    next_heading = re.search(r"^## ", section, flags=re.MULTILINE)
    if next_heading:
        section = section[: next_heading.start()]
    match = re.search(r"^```[^\n]*\n(.*?)^```", section, flags=re.MULTILINE | re.DOTALL)
    return match.group(1) if match else None


def word_count(text: str) -> int:
    return len(text.split())


class InstructionBlockParserTest(unittest.TestCase):
    def test_reads_only_the_block_under_the_heading(self):
        text = "# T\n```\nnot this\n```\n## Scheduled-task instruction\nIntro.\n```\none two three\n```\n## Next\n```\nno\n```\n"
        self.assertEqual(instruction_block(text), "one two three\n")

    def test_missing_heading_gives_none(self):
        self.assertIsNone(instruction_block("# T\n```\nx\n```\n"))


class ScheduledTaskInstructionTest(unittest.TestCase):
    """@B-003-1: the scheduled task only points to the repo skill."""

    def setUp(self):
        self.assertTrue(os.path.isfile(OPS_DOC), f"missing {OPS_DOC}")
        block = instruction_block(_read(OPS_DOC))
        self.assertIsNotNone(block, f"no fenced block under '{INSTRUCTION_HEADING}' in docs/ops/nightly.md")
        assert block is not None
        self.block = block

    def test_instruction_has_at_most_120_words(self):
        words = word_count(self.block)
        print(f"\nscheduled-task instruction: {words} words (max {MAX_WORDS})")
        self.assertLessEqual(words, MAX_WORDS)

    def test_instruction_names_skill_and_mode(self):
        self.assertIn("nightly-run", self.block)
        self.assertRegex(self.block, r"\bmode=cloud\b")

    def test_instruction_forbids_models_below_sonnet(self):
        self.assertRegex(self.block, r"(?i)sub-agent")
        self.assertRegex(self.block, r"\bSonnet\b")
        self.assertRegex(self.block, r"(?i)\bnever\b")


class NightlyRunSkillTest(unittest.TestCase):
    """@B-003-12: open loops finish before new issues start."""

    def setUp(self):
        self.assertTrue(os.path.isfile(SKILL), f"missing {SKILL}")
        self.text = _read(SKILL)

    def test_skill_has_frontmatter_name(self):
        self.assertRegex(self.text, r"\A---\nname: nightly-run\n")

    def test_skill_takes_queue_order_as_is(self):
        self.assertIn("make nightly-queue", self.text)
        self.assertRegex(self.text, r"(?i)order as is")
        self.assertRegex(self.text, r"(?i)never re-?order")

    def test_skill_finishes_open_loops_before_new_issues(self):
        self.assertIn("@B-003-12", self.text)
        self.assertRegex(self.text, r"LOOP-OPEN[^\n]*before[^\n]*NEW")


if __name__ == "__main__":
    unittest.main()
