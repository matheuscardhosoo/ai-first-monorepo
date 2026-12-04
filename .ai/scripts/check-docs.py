#!/usr/bin/env python3
"""
Human Guide Drift Auditor.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Keeps the human guide (README.md, docs/index.md, docs/guide/*.md) true to the repository:
- Every `make <target>` written in code (inline or fenced) names a real Makefile target.
  Flags (`-s`, `-k`) and variables (`DOMAIN=x`) before the target are skipped. A call
  with `-C <dir>` or `-f <file>` uses another Makefile, so it is not checked.
- Every relative link (with or without a "title", with %-encoding decoded) resolves to an
  existing file or folder inside the repository. Absolute links (`/x`) fail.
- A relative link in a file under docs/ stays inside docs/, the GitHub Pages source.
  A file outside docs/ does not exist on the site: use the full GitHub URL instead.
- Every link to this repository's master branch on GitHub (from docs/_config.yml
  `repository: owner/name`) resolves to an existing path.
- No Markdown file under docs/ contains Liquid (`{{` or `{%`), except the allow-listed
  pages in LIQUID_ALLOWED. Jekyll would run it, which blanks text or breaks the build.
- docs/guide/reference.md names, in backticks, every documented Makefile target
  (`target: ## help`), every skill in .ai/skills/ and every agent in .claude/agents/.
So a change that adds a command, a skill or an agent must also update the guide.
"""

import glob
import os
import re
import sys
from urllib.parse import unquote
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
DOCS_DIR = "docs"
LIQUID_ALLOWED = {"docs/guide/status.md"}

_TARGET = re.compile(r"^([A-Za-z0-9_-]+):(?!=)")
_DOC_TARGET = re.compile(r"^([A-Za-z0-9_-]+):.*?##")
_INLINE_CODE = re.compile(r"`([^`\n]+)`")
_MAKE_CALL = re.compile(r"(?:^|[\s(;&|])make((?:\s+[^\s;&|)`]+)+)")
_MAKE_TARGET = re.compile(r"^[a-z][a-z0-9_-]*$")
_MAKE_OTHER_FILE = ("-C", "-f", "--directory", "--file", "--makefile")
_LINK = re.compile(r"\]\(([^)\s]+)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\)")
_LIQUID = re.compile(r"\{\{|\{%")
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


def make_target(args: List[str]) -> Optional[str]:
    """Return the first target of a `make` call, or None to skip the call.

    Skips flags (`-s`, `-k`) and variables (`DOMAIN=x`). Returns None for calls that
    read another Makefile (`-C dir`, `-f file`) and for calls without a target.
    """
    for arg in args:
        if arg in _MAKE_OTHER_FILE or arg.startswith(("-C", "-f", "--directory=", "--file=", "--makefile=")):
            return None
        if arg.startswith("-") or "=" in arg:
            continue
        return arg if _MAKE_TARGET.match(arg) else None
    return None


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
        self._check_liquid()

    def _check_liquid(self):
        pattern = os.path.join(self.repo_root, DOCS_DIR, "**", "*.md")
        for path in sorted(glob.glob(pattern, recursive=True)):
            rel = os.path.relpath(path, self.repo_root).replace(os.sep, "/")
            if rel in LIQUID_ALLOWED:
                continue
            self.checked_count += 1
            for number, line in enumerate(_read(path).splitlines(), start=1):
                if _LIQUID.search(line):
                    self.add_violation(
                        file=rel,
                        line=number,
                        message="Liquid syntax (`{{` or `{%`) in a docs/ page: Jekyll runs it on GitHub Pages.",
                        fix="Rewrite the text without `{{` / `{%`, or add the page to LIQUID_ALLOWED in .ai/scripts/check-docs.py.",
                    )
                    break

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

    def _repo_slug(self) -> Optional[str]:
        path = os.path.join(self.repo_root, PAGES_CONFIG)
        if not os.path.isfile(path):
            return None
        match = _REPOSITORY.search(_read(path))
        return match.group(1) if match else None

    def _repo_link_pattern(self) -> Optional["re.Pattern[str]"]:
        found = self._repo_slug()
        if found is None:
            return None
        slug = re.escape(found)
        return re.compile(rf"^https://github\.com/{slug}/(?:blob|tree)/master/([^#?]+)")

    def _check_make_calls(self, rel: str, text: str, targets: Set[str]):
        for number, code in code_lines(text):
            for match in _MAKE_CALL.finditer(code):
                target = make_target(match.group(1).split())
                if target is None:
                    continue
                self.checked_count += 1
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
                problem = self._link_problem(rel, href, target)
                if problem:
                    self.add_violation(file=rel, line=number, message=problem[0], fix=problem[1])
                    continue
                if not os.path.exists(target):
                    self.add_violation(
                        file=rel,
                        line=number,
                        message=f"Link target `{href}` does not exist.",
                        fix="Point the link at an existing path, or remove it.",
                    )

    def _link_problem(self, rel: str, href: str, target: str) -> Optional[Tuple[str, str]]:
        """Return (message, fix) when a link is wrong for where it lives, else None."""
        root = os.path.realpath(self.repo_root)
        if re.match(r"^[a-z][a-z0-9+.-]*:", href):
            return None
        if href.startswith("/"):
            return (
                f"Link target `{href}` is an absolute path; it means different things on GitHub and on Pages.",
                "Use a relative path, or the full GitHub URL.",
            )
        real = os.path.realpath(target)
        if real != root and not real.startswith(root + os.sep):
            return (f"Link target `{href}` leaves the repository.", "Point the link at a path inside the repository.")
        docs = os.path.join(root, DOCS_DIR)
        if rel.startswith(DOCS_DIR + "/") and real != docs and not real.startswith(docs + os.sep):
            inside = os.path.relpath(real, root).replace(os.sep, "/")
            slug = self._repo_slug() or "<owner>/<repo>"
            url = f"https://github.com/{slug}/blob/master/{inside}"
            return (
                f"Link target `{href}` is outside docs/, so it is dead on GitHub Pages.",
                f"Use the full GitHub URL: {url}",
            )
        return None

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
        path = unquote(href.split("#", 1)[0].split("?", 1)[0])
        if not path:
            return None
        if path.startswith("/"):
            return path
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
