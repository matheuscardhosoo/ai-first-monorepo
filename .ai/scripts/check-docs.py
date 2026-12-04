#!/usr/bin/env python3
"""
Human Guide Drift Auditor.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Keeps the human guide (README.md, docs/index.md, docs/guide/*.md) true to the repository:
- Every `make <target>` written in code (inline or fenced) names a real Makefile target.
- Every relative link resolves to an existing file or folder.
- Every link to this repository's master branch on GitHub (from docs/_config.yml
  `repository: owner/name`) resolves to an existing path.
- docs/guide/reference.md names, in backticks, every documented Makefile target
  (`target: ## help`), every skill in .ai/skills/ and every agent in .claude/agents/.
So a change that adds a command, a skill or an agent must also update the guide.
"""

import glob
import os
import re
import sys
from typing import Dict, Iterator, List, Optional, Set, Tuple

current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(os.path.dirname(current_dir))
common_dir = os.path.join(repo_root, "packages", "common")
if common_dir not in sys.path:
    sys.path.insert(0, common_dir)
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from agentic_validator import BaseAgenticValidator

README = "README.md"
GUIDE_GLOBS = ("docs/index.md", "docs/guide/*.md")
REFERENCE = "docs/guide/reference.md"
PAGES_CONFIG = "docs/_config.yml"
MAKEFILE = "Makefile"

_TARGET = re.compile(r"^([A-Za-z0-9_-]+):(?!=)")
_DOC_TARGET = re.compile(r"^([A-Za-z0-9_-]+):.*?##")
_INLINE_CODE = re.compile(r"`([^`\n]+)`")
_MAKE_CALL = re.compile(r"(?:^|[\s(;&|])make\s+(?:-s\s+)?([a-z][a-z0-9_-]*)")
_LINK = re.compile(r"\]\(([^)\s]+)\)")
_REPOSITORY = re.compile(r"^repository:\s*[\"']?([\w.-]+/[\w.-]+)[\"']?\s*$", re.MULTILINE)
_FENCE = ("```", "~~~")


def _read(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def code_lines(text: str) -> Iterator[Tuple[int, str]]:
    """Yield (line number, code text) for fenced block lines and inline code spans."""
    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith(_FENCE):
            in_fence = not in_fence
            continue
        if in_fence:
            yield number, line
        else:
            for match in _INLINE_CODE.finditer(line):
                yield number, match.group(1)


def prose_lines(text: str) -> Iterator[Tuple[int, str]]:
    """Yield (line number, line) for lines outside fenced code blocks."""
    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith(_FENCE):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield number, line


class DocsValidator(BaseAgenticValidator):
    rule_name: str = "The human guide matches the repository"
    validator_name: str = "check_docs"

    def execute_validation(self):
        targets, documented = self._make_targets()
        repo_link = self._repo_link_pattern()
        files = self._guide_files()
        self.metadata["files"] = files

        for rel in files:
            text = _read(os.path.join(self.repo_root, rel))
            self._check_make_calls(rel, text, targets)
            self._check_links(rel, text, repo_link)

        self._check_reference(documented)

    def _guide_files(self) -> List[str]:
        files: List[str] = []
        if os.path.isfile(os.path.join(self.repo_root, README)):
            files.append(README)
        else:
            self.add_violation(file=README, message="README.md does not exist.", fix="Restore the root README.md.")
        for pattern in GUIDE_GLOBS:
            for path in sorted(glob.glob(os.path.join(self.repo_root, pattern))):
                files.append(os.path.relpath(path, self.repo_root).replace(os.sep, "/"))
        return files

    def _make_targets(self) -> Tuple[Set[str], List[str]]:
        path = os.path.join(self.repo_root, MAKEFILE)
        if not os.path.isfile(path):
            self.add_violation(file=MAKEFILE, message="Makefile does not exist.", fix="Restore the root Makefile.")
            return set(), []
        targets: Set[str] = set()
        documented: List[str] = []
        for line in _read(path).splitlines():
            match = _TARGET.match(line)
            if match and match.group(1) != ".PHONY":
                targets.add(match.group(1))
            doc = _DOC_TARGET.match(line)
            if doc:
                documented.append(doc.group(1))
        return targets, documented

    def _repo_link_pattern(self) -> Optional["re.Pattern[str]"]:
        path = os.path.join(self.repo_root, PAGES_CONFIG)
        if not os.path.isfile(path):
            return None
        match = _REPOSITORY.search(_read(path))
        if not match:
            return None
        slug = re.escape(match.group(1))
        return re.compile(rf"^https://github\.com/{slug}/(?:blob|tree)/master/([^#?]+)")

    def _check_make_calls(self, rel: str, text: str, targets: Set[str]):
        for number, code in code_lines(text):
            for match in _MAKE_CALL.finditer(code):
                self.checked_count += 1
                target = match.group(1)
                if target not in targets:
                    self.add_violation(
                        file=rel,
                        line=number,
                        message=f"`make {target}` is not a target in the Makefile.",
                        fix=f"Fix the command name, or add a `{target}` target to the Makefile.",
                    )

    def _check_links(self, rel: str, text: str, repo_link: Optional["re.Pattern[str]"]):
        base = os.path.dirname(os.path.join(self.repo_root, rel))
        for number, line in prose_lines(text):
            for match in _LINK.finditer(line):
                href = match.group(1)
                target = self._resolve(href, base, repo_link)
                if target is None:
                    continue
                self.checked_count += 1
                if not os.path.exists(target):
                    self.add_violation(
                        file=rel,
                        line=number,
                        message=f"Link target `{href}` does not exist.",
                        fix="Point the link at an existing path, or remove it.",
                    )

    def _resolve(self, href: str, base: str, repo_link: Optional["re.Pattern[str]"]) -> Optional[str]:
        if href.startswith("#") or href.startswith("{{"):
            return None
        if re.match(r"^[a-z][a-z0-9+.-]*:", href):
            if repo_link is None:
                return None
            match = repo_link.match(href)
            if not match:
                return None
            return os.path.join(self.repo_root, match.group(1).rstrip("/"))
        path = href.split("#", 1)[0].split("?", 1)[0]
        if not path:
            return None
        return os.path.normpath(os.path.join(base, path))

    def _check_reference(self, documented: List[str]):
        path = os.path.join(self.repo_root, REFERENCE)
        if not os.path.isfile(path):
            self.add_violation(
                file=REFERENCE,
                message=f"{REFERENCE} does not exist.",
                fix="Restore the reference page; it lists every command, skill and agent.",
            )
            return
        named = {code for _, code in code_lines(_read(path))}
        words: Set[str] = set()
        for code in named:
            words.update(re.findall(r"[A-Za-z0-9_-]+", code))

        expected: Dict[str, List[str]] = {
            "Makefile target": documented,
            "skill": self._names(".ai/skills/*/SKILL.md", folder=True),
            "agent": self._names(".claude/agents/*.md", folder=False),
        }
        for kind, names in expected.items():
            for name in names:
                self.checked_count += 1
                if name not in words:
                    self.add_violation(
                        file=REFERENCE,
                        message=f"The {kind} `{name}` is not named in the reference.",
                        fix=f"Add `{name}` (in backticks) to {REFERENCE} with one plain sentence on what it does.",
                    )

    def _names(self, pattern: str, folder: bool) -> List[str]:
        names = []
        for path in sorted(glob.glob(os.path.join(self.repo_root, pattern))):
            if folder:
                names.append(os.path.basename(os.path.dirname(path)))
            else:
                names.append(os.path.splitext(os.path.basename(path))[0])
        return names


if __name__ == "__main__":
    sys.exit(DocsValidator.main())
