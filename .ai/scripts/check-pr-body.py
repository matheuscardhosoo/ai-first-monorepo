#!/usr/bin/env python3
"""
PR body checker (behavior @B-003-10).

Usage:
  check-pr-body.py <body.md> [--branch <b>]       check one PR body against .ai/templates/06-pull-request.md
  check-pr-body.py --check-template-sync [--root] check .github/pull_request_template.md equals the template

The first line is `Closes #<n>`. Only on the template update branch (`--branch template/update`)
may it be `Template release: v<major>.<minor>.<patch>` instead: that pull request has no issue.

Prints a JSON report {"status": "PASS"|"FAIL", "violations": [...]} and exits 1 on any violation.
Stdlib only.
"""

import argparse
import json
import os
import re
import sys
from typing import Dict, List, Optional

TEMPLATE = ".ai/templates/06-pull-request.md"
GITHUB_TEMPLATE = ".github/pull_request_template.md"
SECTIONS = (
    "## What changed",
    "## Acceptance criteria",
    "## Behaviors covered",
    "## Review loop",
    "## Follow-ups (out of scope)",
)
FOOTER = "🤖 Generated with [Claude Code](https://claude.com/claude-code)"
SESSION_LINK = "claude.ai/code/session"
CLOSES_RE = re.compile(r"^Closes #\S+\s*$")
TEMPLATE_UPDATE_BRANCH = "template/update"
TEMPLATE_RELEASE_RE = re.compile(r"^Template release: v\d+\.\d+\.\d+\s*$")
NA_RE = re.compile(r"^N/A\s+[—–-]+\s+\S")

Violation = Dict[str, object]


def _violation(message: str, fix: str, line: Optional[int] = None) -> Violation:
    item: Violation = {"message": message, "fix": fix}
    if line is not None:
        item["line"] = line
    return item


def check_body(text: str, branch: Optional[str] = None) -> List[Violation]:
    """Return every way `text` differs from the PR body template. Empty list = valid.
    `branch` is the PR head branch; it matters only for the template update proposal."""
    lines = text.splitlines()
    violations: List[Violation] = []

    first = next((ln for ln in lines if ln.strip()), "")
    release_ok = branch == TEMPLATE_UPDATE_BRANCH and bool(TEMPLATE_RELEASE_RE.match(first.strip()))
    if not CLOSES_RE.match(first.strip()) and not release_ok:
        violations.append(_violation("The first line must be `Closes #<n>`.", "Start the body with `Closes #<issue>`."))

    positions: Dict[str, int] = {}
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped in SECTIONS and stripped not in positions:
            positions[stripped] = index

    for section in SECTIONS:
        if section not in positions:
            violations.append(_violation(f"Missing section `{section}`.", f"Add `{section}` (or `N/A — <reason>` under it)."))

    present = [s for s in SECTIONS if s in positions]
    if [positions[s] for s in present] != sorted(positions[s] for s in present):
        found = sorted(present, key=lambda s: positions[s])
        violations.append(
            _violation(
                "Sections are out of order: found " + ", ".join(found) + ".",
                "Order the sections as in " + TEMPLATE + ": " + ", ".join(SECTIONS) + ".",
            )
        )

    for section in present:
        start = positions[section] + 1
        body: List[str] = []
        for line in lines[start:]:
            stripped = line.strip()
            if stripped.startswith("## ") or stripped == "---":
                break
            if stripped:
                body.append(stripped)
        if not body:
            violations.append(_violation(f"Section `{section}` is empty.", "Fill it, or write `N/A — <reason>`."))
        elif body[0].startswith("N/A") and not NA_RE.match(body[0]):
            violations.append(
                _violation(f"Section `{section}` has `N/A` without a reason.", "Write `N/A — <reason>`.", start + 1)
            )

    for index, line in enumerate(lines, start=1):
        if SESSION_LINK in line:
            violations.append(
                _violation(f"Line links a session ({SESSION_LINK}).", "Remove the session link.", index)
            )

    tail = [ln.strip() for ln in lines if ln.strip()]
    if len(tail) < 2 or tail[-1] != FOOTER or tail[-2] != "---":
        violations.append(
            _violation("Wrong footer: the body must end with a `---` line and the footer `" + FOOTER + "`.", "Use the footer from " + TEMPLATE + ".")
        )

    return violations


def check_template_sync(root: str) -> List[Violation]:
    """Return a violation unless the GitHub template is a byte copy of the canonical template."""
    contents = []
    for rel in (TEMPLATE, GITHUB_TEMPLATE):
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            return [_violation(f"`{rel}` does not exist.", f"cp {TEMPLATE} {GITHUB_TEMPLATE}")]
        with open(path, "rb") as f:
            contents.append(f.read())
    if contents[0] != contents[1]:
        return [_violation(f"`{GITHUB_TEMPLATE}` differs from `{TEMPLATE}`.", f"cp {TEMPLATE} {GITHUB_TEMPLATE}")]
    return []


def _repo_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check a PR body against the PR template.")
    parser.add_argument("body", nargs="?", help="Path to the PR body markdown file")
    parser.add_argument("--check-template-sync", action="store_true", help="Check the GitHub template copy")
    parser.add_argument("--root", default=None, help="Repository root (default: this repo)")
    parser.add_argument("--branch", default=None, help="PR head branch; template/update allows `Template release: v<semver>`")
    args = parser.parse_args(argv)

    if args.check_template_sync:
        target = "template-sync"
        violations = check_template_sync(args.root or _repo_root())
    elif not args.body:
        target = ""
        violations = [_violation("No body file given.", "make check-pr-body BODY=<file>")]
    elif not os.path.isfile(args.body):
        target = args.body
        violations = [_violation(f"Body file `{args.body}` does not exist.", "Save the PR body to a file first.")]
    else:
        target = args.body
        with open(args.body, "r", encoding="utf-8") as f:
            violations = check_body(f.read(), branch=args.branch)

    report = {"status": "FAIL" if violations else "PASS", "target": target, "violations": violations}
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
