#!/usr/bin/env python3
"""
Agent Instruction Drift Auditor.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Enforces:
- AGENTS.md is the only file with project guidance.
- CLAUDE.md and GEMINI.md are thin wrappers that import AGENTS.md.
- Legacy instruction files (.cursorrules, guidelines.md) do not exist.
- Every .ai/skills/<name>/SKILL.md has frontmatter: name equals the folder, description 1..1024 chars.
- No loose .md skill files (except CONVENTIONS.md, GITHUB.md); .claude/skills links to ../.ai/skills.
- Every .claude/agents/*.md has name, description and model in frontmatter.
"""

import os
import sys
from typing import Dict, List, Optional

# Ensure script can locate base validator
current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(os.path.dirname(current_dir))
common_dir = os.path.join(repo_root, "packages", "common")
if common_dir not in sys.path:
    sys.path.insert(0, common_dir)
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from agentic_validator import BaseAgenticValidator

CANONICAL = "AGENTS.md"
WRAPPERS = {"CLAUDE.md": "@AGENTS.md", "GEMINI.md": "@./AGENTS.md"}
FORBIDDEN = (".cursorrules", "guidelines.md")
MAX_WRAPPER_BYTES = 1500
SKILLS_DIR = ".ai/skills"
SKILLS_LINK = ".claude/skills"
SKILLS_LINK_TARGET = "../.ai/skills"
SKILLS_ALLOWED_FILES = {"CONVENTIONS.md", "GITHUB.md"}
AGENTS_DIR = ".claude/agents"
AGENT_FIELDS = ("name", "description", "model")
MAX_DESCRIPTION_CHARS = 1024
AGENT_MODEL_ALIASES = {"opus", "sonnet", "haiku", "inherit"}
BLOCK_SCALARS = {">", "|", ">-", "|-", ">+", "|+"}


def _unquote(value: str) -> str:
    """Strip one matching pair of YAML quotes around a scalar."""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_frontmatter(text: str) -> Optional[Dict[str, str]]:
    """Return the top-level `key: value` pairs of a leading `---` block, or None."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    fields: Dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return fields
        if line and not line[0].isspace() and ":" in line:
            key, _, value = line.partition(":")
            fields[key.strip()] = _unquote(value.strip())
    return None


class AgentDocsValidator(BaseAgenticValidator):
    rule_name: str = "Single source of truth for agent instructions"
    validator_name: str = "check_agent_docs"

    def _read_lines(self, name: str) -> Optional[List[str]]:
        """Return the file's lines, or record a violation and return None."""
        self.checked_count += 1
        path = os.path.join(self.repo_root, name)
        if not os.path.isfile(path):
            self.add_violation(file=name, message=f"{name} does not exist.", fix=f"Restore {name}.")
            return None
        with open(path, "r", encoding="utf-8") as f:
            return [line.rstrip() for line in f.read().splitlines()]

    def execute_validation(self):
        canonical = self._read_lines(CANONICAL) or []
        headings = {line for line in canonical if line.startswith("## ")}

        for name, import_line in WRAPPERS.items():
            lines = self._read_lines(name)
            if lines is None:
                continue
            if import_line not in lines:
                self.add_violation(
                    file=name,
                    message=f"Missing the line '{import_line}'.",
                    fix=f"Add '{import_line}' on its own line.",
                )
            size = os.path.getsize(os.path.join(self.repo_root, name))
            if size > MAX_WRAPPER_BYTES:
                self.add_violation(
                    file=name,
                    message=f"File is {size} bytes; the limit is {MAX_WRAPPER_BYTES}.",
                    fix=f"Move project guidance to {CANONICAL}.",
                )
            for number, line in enumerate(lines, start=1):
                if line in headings:
                    self.add_violation(
                        file=name,
                        line=number,
                        message=f"Heading '{line}' duplicates {CANONICAL}.",
                        fix=f"Delete the section. {CANONICAL} is imported by '{import_line}'.",
                    )

        for name in FORBIDDEN:
            self.checked_count += 1
            if os.path.lexists(os.path.join(self.repo_root, name)):
                self.add_violation(
                    file=name,
                    message=f"{name} must not exist.",
                    fix=f"Delete {name}. Put guidance in {CANONICAL}.",
                )

        self._check_skills()
        self._check_agents()

    def _frontmatter(self, rel: str) -> Optional[Dict[str, str]]:
        """Return the file's frontmatter, or record a violation and return None."""
        self.checked_count += 1
        path = os.path.join(self.repo_root, rel)
        if not os.path.isfile(path):
            self.add_violation(file=rel, message=f"{rel} does not exist.", fix=f"Create {rel}.")
            return None
        with open(path, "r", encoding="utf-8-sig") as f:
            fields = parse_frontmatter(f.read())
        if fields is None:
            self.add_violation(
                file=rel,
                message="Missing or unclosed '---' frontmatter block.",
                fix="Start the file with a '---' block that has the required fields.",
            )
        return fields

    def _check_skills(self):
        skills = os.path.join(self.repo_root, SKILLS_DIR)
        if not os.path.isdir(skills):
            return
        for entry in sorted(os.listdir(skills)):
            full = os.path.join(skills, entry)
            rel = f"{SKILLS_DIR}/{entry}"
            if os.path.isdir(full):
                rel = f"{rel}/SKILL.md"
                fields = self._frontmatter(rel)
                if fields is None:
                    continue
                if fields.get("name") != entry:
                    self.add_violation(
                        file=rel,
                        message=f"Frontmatter name '{fields.get('name', '')}' must equal the folder '{entry}'.",
                        fix=f"Set 'name: {entry}'.",
                    )
                description = fields.get("description", "")
                if description in BLOCK_SCALARS:
                    self.add_violation(
                        file=rel,
                        message=f"description uses a YAML block scalar ('{description}'); its length cannot be checked.",
                        fix="Write the description on one line after 'description:'.",
                    )
                elif not description or len(description) > MAX_DESCRIPTION_CHARS:
                    self.add_violation(
                        file=rel,
                        message=f"description must be 1..{MAX_DESCRIPTION_CHARS} chars (is {len(description)}).",
                        fix="Write a one-paragraph description that says when to use the skill.",
                    )
            elif entry.endswith(".md") and entry not in SKILLS_ALLOWED_FILES:
                self.checked_count += 1
                self.add_violation(
                    file=rel,
                    message="Loose skill file. Skills are folders with a SKILL.md.",
                    fix=f"Move it to {SKILLS_DIR}/<name>/SKILL.md.",
                )
        self.checked_count += 1
        link = os.path.join(self.repo_root, SKILLS_LINK)
        if not os.path.islink(link) or os.readlink(link) != SKILLS_LINK_TARGET:
            self.add_violation(
                file=SKILLS_LINK,
                message=f"{SKILLS_LINK} must be a symlink to {SKILLS_LINK_TARGET}.",
                fix=f"Run: ln -s {SKILLS_LINK_TARGET} {SKILLS_LINK}",
            )

    def _check_agents(self):
        agents = os.path.join(self.repo_root, AGENTS_DIR)
        if not os.path.isdir(agents):
            return
        for entry in sorted(os.listdir(agents)):
            if not entry.endswith(".md"):
                continue
            rel = f"{AGENTS_DIR}/{entry}"
            fields = self._frontmatter(rel)
            if fields is None:
                continue
            missing = [key for key in AGENT_FIELDS if not fields.get(key)]
            if missing:
                self.add_violation(
                    file=rel,
                    message=f"Frontmatter is missing: {', '.join(missing)}.",
                    fix="Add the missing fields (model pins the cost tier).",
                )
                continue
            stem = entry[: -len(".md")]
            if fields["name"] != stem:
                self.add_violation(
                    file=rel,
                    message=f"Frontmatter name '{fields['name']}' must equal the file name '{stem}'.",
                    fix=f"Set 'name: {stem}'.",
                )
            model = fields["model"]
            if model not in AGENT_MODEL_ALIASES and not model.startswith("claude-"):
                self.add_violation(
                    file=rel,
                    message=f"Unknown model '{model}'.",
                    fix=f"Use one of {', '.join(sorted(AGENT_MODEL_ALIASES))} or a full claude-* model id.",
                )


if __name__ == "__main__":
    sys.exit(AgentDocsValidator.main())
