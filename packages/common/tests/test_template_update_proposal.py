"""Tests for the template update proposal (`make template-update` without DRY_RUN).

Behaviors @B-004-11, @B-004-15, @B-004-18, @B-004-19, @B-004-20. The pure core is in
.ai/scripts/template_sync.py (`release_notes`, `manual_changes`, `render_body`, `add_changelog_line`);
the shell is .ai/scripts/template-update.py. The end-to-end tests use local temporary git
repositories (a template with release tags, a product clone and its bare `origin`) and a `gh`
double. No network and no code host.
"""

import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from typing import Dict, List, Mapping, Optional, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPTS = os.path.join(REPO_ROOT, ".ai", "scripts")


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, filename))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


template_sync = _load("template_sync", "template_sync.py")
template_update = _load("template_update", "template-update.py")
check_pr_body = _load("check_pr_body", "check-pr-body.py")

BRANCH = "template/update"
MANUAL_LINE = "`AGENTS.md`: Mention `make template-update` under Commands."
CHANGELOG = """# Changelog

## [Unreleased]
- Unreleased work.

## [v0.3.0] - 2026-12-10
### Added
- Tool script.

### Needs manual change
- """ + MANUAL_LINE + """

## [0.2.0] - 2026-12-08
### Fixed
- Guide step.

## [v0.1.0] - 2026-12-01
- First release.
"""


# --------------------------------------------------------------------------- pure core


class ReleaseNotesTest(unittest.TestCase):
    def test_sections_of_the_versions_after_from_up_to_to(self) -> None:
        notes = template_sync.release_notes(CHANGELOG, "v0.1.0", "v0.3.0")
        self.assertEqual([version for version, _ in notes], ["v0.2.0", "v0.3.0"])
        self.assertEqual(notes[0][1], "### Fixed\n- Guide step.")
        self.assertIn("### Needs manual change", notes[1][1])

    def test_to_version_bounds_the_range(self) -> None:
        notes = template_sync.release_notes(CHANGELOG, "v0.1.0", "v0.2.0")
        self.assertEqual([version for version, _ in notes], ["v0.2.0"])

    def test_manual_change_lines(self) -> None:
        notes = template_sync.release_notes(CHANGELOG, "v0.1.0", "v0.3.0")
        self.assertEqual(template_sync.manual_changes(notes), [MANUAL_LINE])

    def test_no_release_sections(self) -> None:
        self.assertEqual(template_sync.release_notes("# Changelog\n\n## [Unreleased]\n", "v0.1.0", "v0.2.0"), [])


def _report():
    conflict = template_sync.FilePlan(path="docs/limit.md", action="conflict", content=b"x", mode=0o100644,
                                      reason="changed on the same lines in the template and locally; markers written")
    merged = template_sync.FilePlan(path="docs/guide.md", action="merge", content=b"x", mode=0o100644,
                                    reason="changed in the template and locally; merged")
    notes = template_sync.release_notes(CHANGELOG, "v0.1.0", "v0.3.0")
    return template_sync.update_report("v0.1.0", "v0.3.0", [conflict, merged],
                                       ["docs/moved.md: shared before, starter now"] + template_sync.manual_changes(notes),
                                       notes)


class RenderBodyTest(unittest.TestCase):
    def test_first_line_and_section_order(self) -> None:
        body = template_sync.render_body(_report())
        self.assertEqual(body.splitlines()[0], "Template release: v0.3.0")
        order = [body.index(f"### {title}") for title in ("Conflicts (1)", "Needs manual change (2)",
                                                           "Kept deleted (0)", "Changed (1)", "Release notes")]
        self.assertEqual(order, sorted(order))
        self.assertIn("- `docs/limit.md`: changed on the same lines", body)
        self.assertIn(MANUAL_LINE, body)
        self.assertIn("N/A — template release", body)

    def test_release_notes_are_quoted_as_data(self) -> None:
        body = template_sync.render_body(_report())
        self.assertIn("#### v0.2.0\n> ### Fixed\n> - Guide step.", body)
        self.assertIn("#### v0.3.0", body)

    def test_body_passes_the_pr_body_check_only_for_the_proposal_branch(self) -> None:  # @B-004-19
        body = template_sync.render_body(_report())
        self.assertEqual(check_pr_body.check_body(body, branch=BRANCH), [])
        self.assertNotEqual(check_pr_body.check_body(body), [])


class ChangelogLineTest(unittest.TestCase):
    def test_adds_exactly_one_line_under_unreleased(self) -> None:
        text = "# Changelog\n\n## [Unreleased]\n\n### Added\n- Ours.\n\n## [v0.1.0]\n- Old.\n"
        result = template_sync.add_changelog_line(text, "- Template update: v0.1.0 -> v0.3.0.")
        self.assertEqual(result, "# Changelog\n\n## [Unreleased]\n\n- Template update: v0.1.0 -> v0.3.0.\n"
                                 "### Added\n- Ours.\n\n## [v0.1.0]\n- Old.\n")

    def test_missing_unreleased_section_is_an_error(self) -> None:
        with self.assertRaises(ValueError):
            template_sync.add_changelog_line("# Changelog\n", "- x")


# --------------------------------------------------------------------------- end to end


def _git(cwd: str, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _write(root: str, files: Mapping[str, Optional[str]]) -> None:
    for rel, text in files.items():
        path = os.path.join(root, rel)
        if text is None:
            if os.path.exists(path):
                os.remove(path)
            continue
        os.makedirs(os.path.dirname(path) or root, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)


def _init(path: str, bare: bool = False) -> None:
    os.makedirs(path)
    _git(path, "init", "-q", "-b", "master", *(["--bare"] if bare else []))
    _git(path, "config", "gc.auto", "0")
    _git(path, "config", "maintenance.auto", "false")
    if not bare:
        _git(path, "config", "user.email", "t@example.com")
        _git(path, "config", "user.name", "t")


def _commit(path: str, message: str) -> None:
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "--allow-empty", "-m", message)


def _project(name: str, repository: str, version: str, template: Optional[Dict[str, str]]) -> str:
    return json.dumps({
        "schema": 1,
        "identity": {"name": name, "repository": repository, "description": "A test repository.",
                     "issue_prefix": "XYZ" if template is None else "INV"},
        "version": version,
        "template": template,
    }, indent=2) + "\n"


FILE_MAP = json.dumps({
    "schema": 1,
    "groups": {
        "shared": [".ai/template-sync/files.json", "docs/guide.md", "docs/tool.sh"],
        "starter": [".ai/template-sync/project.json", "AGENTS.md", "CHANGELOG.md"],
        "example": [],
        "history": ["docs/backlog/", "docs/epics/", "docs/plans/", "docs/specs/"],
    },
    "reset_on_onboard": ["CHANGELOG.md"],
}, indent=2) + "\n"


def _template_changelog(*sections: str) -> str:
    return "# Changelog\n\n## [Unreleased]\n\n" + "\n".join(sections)


V2_NOTES = "## [v0.2.0] - 2026-12-08\n### Fixed\n- Guide step 4.\n"
V3_NOTES = "## [v0.3.0] - 2026-12-10\n### Added\n- Tool script.\n\n### Needs manual change\n- " + MANUAL_LINE + "\n"


class GhDouble:
    """Records every `gh` call. Knows 1 open pull request after the first `pr create`."""

    def __init__(self) -> None:
        self.calls: List[List[str]] = []
        self.bodies: List[str] = []
        self.open_pr: Optional[int] = None

    def __call__(self, args: List[str]) -> Tuple[int, str]:
        self.calls.append(list(args))
        if args[:2] == ["pr", "list"]:
            return 0, json.dumps([{"number": self.open_pr, "url": "https://example.test/pull/7"}] if self.open_pr else [])
        if args[:2] in (["pr", "create"], ["pr", "edit"]):
            with open(args[args.index("--body-file") + 1], encoding="utf-8") as handle:
                self.bodies.append(handle.read())
            if args[1] == "create":
                self.open_pr = 7
            return 0, "https://example.test/pull/7\n"
        return 1, "unexpected gh call"

    def count(self, *prefix: str) -> int:
        return sum(1 for call in self.calls if call[:len(prefix)] == list(prefix))

    def assert_never_merges(self, case: unittest.TestCase) -> None:  # @B-004-20
        for call in self.calls:
            case.assertNotIn("merge", call)
            case.assertNotIn("--auto", call)


class ProposalTest(unittest.TestCase):
    """Template `tmpl-owner/tmpl-repo` (prefix XYZ) with release tags; product `acme/invoice-hub` at v0.1.0."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = os.path.realpath(self._tmp.name)
        self.template = os.path.join(root, "template")
        self.origin = os.path.join(root, "origin.git")
        self.product = os.path.join(root, "product")
        _init(self.template)
        base = {
            ".ai/template-sync/files.json": FILE_MAP,
            ".ai/template-sync/project.json": _project("tmpl-repo", "tmpl-owner/tmpl-repo", "v0.1.0", None),
            "AGENTS.md": "# tmpl-repo\nRules.\n",
            "CHANGELOG.md": _template_changelog("## [v0.1.0] - 2026-12-01\n- First release.\n"),
            "docs/guide.md": "# Guide\n1. Plan.\n",
            "docs/tool.sh": "echo tool\n",
            "docs/epics/EPIC-001.md": "# Template epic\n",
        }
        _write(self.template, base)
        _commit(self.template, "v0.1.0")
        _git(self.template, "tag", "v0.1.0")
        _init(self.origin, bare=True)
        _init(self.product)
        product = {k: v for k, v in base.items() if not k.startswith("docs/epics/")}
        product[".ai/template-sync/project.json"] = _project(
            "invoice-hub", "acme/invoice-hub", "v0.1.0", {"repository": "tmpl-owner/tmpl-repo", "version": "v0.1.0"}
        )
        product["AGENTS.md"] = "# invoice-hub\nOur rules.\n"
        product["CHANGELOG.md"] = "# Changelog\n\nStarted from template.\n\n## [Unreleased]\n\n- Our first change.\n"
        _write(self.product, product)
        _commit(self.product, "onboarded")
        _git(self.product, "remote", "add", "origin", self.origin)
        _git(self.product, "push", "-q", "origin", "master")
        self.head = _git(self.product, "rev-parse", "HEAD")

    def release(self, tag: str, files: Dict[str, Optional[str]], mode_exec: Optional[str] = None) -> None:
        _write(self.template, files)
        if mode_exec:
            os.chmod(os.path.join(self.template, mode_exec), 0o755)
        _commit(self.template, tag)
        _git(self.template, "tag", tag)

    def release_v2(self) -> None:
        self.release("v0.2.0", {
            ".ai/template-sync/project.json": _project("tmpl-repo", "tmpl-owner/tmpl-repo", "v0.2.0", None),
            "CHANGELOG.md": _template_changelog(V2_NOTES, "## [v0.1.0] - 2026-12-01\n- First release.\n"),
            "docs/guide.md": "# Guide\n1. Plan.\n2. See https://github.com/tmpl-owner/tmpl-repo/issues (XYZ-NN).\n",
            "docs/epics/EPIC-002.md": "# Another template epic\n",
            "docs/specs/SPEC-002.md": "# Template spec\n",
            "docs/plans/PLAN-XYZ-2-01.md": "# Template plan\n",
            "docs/backlog/idea.md": "# Template backlog\n",
        })

    def release_v3(self) -> None:
        self.release("v0.3.0", {
            ".ai/template-sync/project.json": _project("tmpl-repo", "tmpl-owner/tmpl-repo", "v0.3.0", None),
            "CHANGELOG.md": _template_changelog(V3_NOTES, V2_NOTES, "## [v0.1.0] - 2026-12-01\n- First release.\n"),
            "AGENTS.md": "# tmpl-repo\nRules. Run make template-update.\n",
            "docs/tool.sh": "#!/bin/sh\necho tool 3\n",
        }, mode_exec="docs/tool.sh")

    def run_update(self, gh: GhDouble) -> Tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = template_update.run(self.product, {"TEMPLATE_URL": self.template}, out=out, err=err, gh=gh)
        return code, out.getvalue(), err.getvalue()

    def remote_head(self) -> str:
        return _git(self.origin, "rev-parse", f"refs/heads/{BRANCH}")

    def assert_checkout_unchanged(self) -> None:
        self.assertEqual(_git(self.product, "status", "--porcelain"), "")
        self.assertEqual(_git(self.product, "rev-parse", "HEAD"), self.head)
        self.assertEqual(_git(self.product, "branch", "--show-current"), "master")

    def test_one_proposal_for_the_latest_release(self) -> None:  # @B-004-11, @B-004-15, @B-004-19, @B-004-20
        self.release_v2()
        self.release_v3()
        gh = GhDouble()
        code, out, err = self.run_update(gh)
        self.assertEqual(code, 0, out + err)
        self.assertEqual((gh.count("pr", "create"), gh.count("pr", "edit")), (1, 0))
        create = next(call for call in gh.calls if call[:2] == ["pr", "create"])
        self.assertIn("chore(template): update to v0.3.0", create)
        self.assertEqual(create[create.index("--head") + 1], BRANCH)
        gh.assert_never_merges(self)
        changed = set(_git(self.origin, "diff", "--name-only", "master", BRANCH).splitlines())
        self.assertEqual(changed, {"docs/guide.md", "docs/tool.sh", ".ai/template-sync/project.json", "CHANGELOG.md"})
        self.assertNotIn("AGENTS.md", changed)  # @B-004-15
        self.assertEqual(_git(self.origin, "ls-tree", BRANCH, "docs/tool.sh").split()[0], "100755")
        self.assertEqual(_git(self.origin, "show", f"{BRANCH}:docs/guide.md"),
                         "# Guide\n1. Plan.\n2. See https://github.com/acme/invoice-hub/issues (INV-NN).")
        project = json.loads(_git(self.origin, "show", f"{BRANCH}:.ai/template-sync/project.json"))
        self.assertEqual(project["template"]["version"], "v0.3.0")
        self.assertEqual(project["identity"]["repository"], "acme/invoice-hub")
        self.assertIn("Template-Update: v0.3.0", _git(self.origin, "log", "-1", "--format=%B", BRANCH))
        numstat = _git(self.origin, "diff", "--numstat", "master", BRANCH, "--", "CHANGELOG.md")
        self.assertEqual(numstat.split()[:2], ["1", "0"])  # @B-004-19: 1 line added
        changelog = _git(self.origin, "show", f"{BRANCH}:CHANGELOG.md")
        self.assertIn("## [Unreleased]\n\n- Template update: v0.1.0 -> v0.3.0.\n- Our first change.", changelog)
        body = gh.bodies[0]
        self.assertEqual(body.splitlines()[0], "Template release: v0.3.0")
        self.assertIn("#### v0.2.0", body)
        self.assertIn("#### v0.3.0", body)
        manual = body[body.index("### Needs manual change"):body.index("### Kept deleted")]
        self.assertIn(MANUAL_LINE, manual)  # @B-004-15
        self.assertEqual(check_pr_body.check_body(body, branch=BRANCH), [])  # @B-004-19
        self.assertIn("https://example.test/pull/7", out)
        self.assert_checkout_unchanged()

    def test_new_release_refreshes_the_open_proposal(self) -> None:  # @B-004-18, @B-004-20
        self.release_v2()
        gh = GhDouble()
        self.assertEqual(self.run_update(gh)[0], 0)
        self.assertEqual(gh.count("pr", "create"), 1)
        self.assertIn("Template-Update: v0.2.0", _git(self.origin, "log", "-1", "--format=%B", BRANCH))
        self.release_v3()
        gh.calls.clear()
        code, out, err = self.run_update(gh)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(gh.count("pr", "create"), 0)
        edit = next(call for call in gh.calls if call[:2] == ["pr", "edit"])
        self.assertEqual(edit[2], "7")
        self.assertIn("chore(template): update to v0.3.0", edit)
        self.assertEqual(gh.bodies[-1].splitlines()[0], "Template release: v0.3.0")
        self.assertIn("Template-Update: v0.3.0", _git(self.origin, "log", "-1", "--format=%B", BRANCH))
        self.assertEqual(_git(self.origin, "rev-list", "--count", f"master..{BRANCH}"), "1")
        gh.assert_never_merges(self)
        self.assert_checkout_unchanged()

    def test_human_commit_on_the_proposal_stops(self) -> None:
        self.release_v2()
        gh = GhDouble()
        self.assertEqual(self.run_update(gh)[0], 0)
        human = os.path.join(os.path.realpath(self._tmp.name), "human")
        _git(os.path.dirname(human), "clone", "-q", "-b", BRANCH, self.origin, human)
        _git(human, "config", "user.email", "h@example.com")
        _git(human, "config", "user.name", "h")
        _write(human, {"docs/guide.md": "# Guide\nResolved by a human.\n"})
        _commit(human, "Resolve the conflict")
        _git(human, "push", "-q", "origin", BRANCH)
        human_head = self.remote_head()
        self.release_v3()
        gh.calls.clear()
        code, out, err = self.run_update(gh)
        self.assertEqual(code, 1, out + err)
        self.assertIn("merge or close the open proposal first", err)
        self.assertEqual(self.remote_head(), human_head)  # no push
        self.assertEqual((gh.count("pr", "create"), gh.count("pr", "edit")), (0, 0))
        self.assert_checkout_unchanged()

    def test_up_to_date_pushes_nothing(self) -> None:
        gh = GhDouble()
        code, out, _ = self.run_update(gh)
        self.assertEqual(code, 0)
        self.assertIn("up to date with v0.1.0", out)
        self.assertEqual(gh.calls, [])
        self.assertEqual(_git(self.origin, "for-each-ref", f"refs/heads/{BRANCH}"), "")


if __name__ == "__main__":
    unittest.main()
