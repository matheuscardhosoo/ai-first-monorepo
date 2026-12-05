"""Tests for the template update plan (`make template-update DRY_RUN=1`).

Behaviors @B-004-12, @B-004-13, @B-004-14, @B-004-16, @B-004-17. The pure core is in
.ai/scripts/template_sync.py (`plan_file`, `choose_target`, `update_paths`); the shell is
.ai/scripts/template-update.py. The end-to-end tests use local temporary git repositories:
a template repository with release tags and a product repository. No network.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from typing import Dict, List, Mapping, Optional, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPTS = os.path.join(REPO_ROOT, ".ai", "scripts")
SCRIPT = os.path.join(SCRIPTS, "template-update.py")


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, filename))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


template_sync = _load("template_sync", "template_sync.py")
template_update = _load("template_update", "template-update.py")

FILE = 0o100644
EXEC = 0o100755
LINK = 0o120000


def blob(text: str, mode: int = FILE):
    return template_sync.Blob(data=text.encode("utf-8"), mode=mode)


def no_merge(local: bytes, base: bytes, new: bytes) -> Tuple[bytes, int]:
    raise AssertionError("merge3 must not be called for this row")


def git_merge(local: bytes, base: bytes, new: bytes) -> Tuple[bytes, int]:
    return template_update.merge_file(local, base, new, target_label="v0.2.0")


GUIDE_BASE = "# Steps\n1. Plan.\n2. Retry max 2 times.\n3. Test.\n"
GUIDE_LOCAL = "# Steps\n1. Plan.\n2. Retry max 3 times.\n3. Test.\n"
GUIDE_NEW = "# Steps\n1. Plan.\n2. Retry max 2 times.\n3. Test.\n4. Release.\n"


# --------------------------------------------------------------------------- plan_file


class PlanFileTest(unittest.TestCase):
    def plan(self, base, new, local, merge3=no_merge):
        return template_sync.plan_file("docs/x.md", base, new, local, merge3)

    def test_row1_no_base_and_no_new_is_a_caller_error(self) -> None:
        with self.assertRaises(ValueError):
            self.plan(None, None, blob("a"))

    def test_row2_template_unchanged_is_skip_whatever_local_is(self) -> None:
        for local in (None, blob("a"), blob("other")):
            self.assertEqual(self.plan(blob("a"), blob("a"), local).action, "skip")

    def test_row3_new_file_is_added_with_its_mode(self) -> None:
        plan = self.plan(None, blob("#!/bin/sh\n", EXEC), None)
        self.assertEqual((plan.action, plan.content, plan.mode), ("add", b"#!/bin/sh\n", EXEC))

    def test_row4_new_file_already_equal_locally_is_skip(self) -> None:
        self.assertEqual(self.plan(None, blob("a"), blob("a")).action, "skip")

    def test_row5_new_file_different_locally_is_a_conflict_that_keeps_local(self) -> None:
        plan = self.plan(None, blob("a"), blob("mine"))
        self.assertEqual((plan.action, plan.content, plan.mode), ("conflict", None, None))

    def test_row6_deleted_on_both_sides_is_skip(self) -> None:
        self.assertEqual(self.plan(blob("a"), None, None).action, "skip")

    def test_row7_template_delete_of_unchanged_file_is_delete(self) -> None:  # @B-004-17
        plan = self.plan(blob("a"), None, blob("a"))
        self.assertEqual((plan.action, plan.content), ("delete", None))

    def test_row8_template_delete_of_changed_file_is_a_conflict_that_keeps_local(self) -> None:  # @B-004-16
        plan = self.plan(blob("a"), None, blob("mine"))
        self.assertEqual((plan.action, plan.content), ("conflict", None))
        self.assertIn("deleted", plan.reason)

    def test_row9_owner_deleted_file_stays_deleted(self) -> None:
        self.assertEqual(self.plan(blob("a"), blob("b"), None).action, "kept_deleted")

    def test_row10_unchanged_locally_is_replaced(self) -> None:
        plan = self.plan(blob("a"), blob("b"), blob("a"))
        self.assertEqual((plan.action, plan.content, plan.mode), ("replace", b"b", FILE))

    def test_row11_both_changed_text_merges_clean(self) -> None:  # @B-004-14
        plan = self.plan(blob(GUIDE_BASE), blob(GUIDE_NEW), blob(GUIDE_LOCAL), git_merge)
        self.assertEqual(plan.action, "merge")
        self.assertEqual(plan.content, b"# Steps\n1. Plan.\n2. Retry max 3 times.\n3. Test.\n4. Release.\n")

    def test_row11_same_line_change_is_a_conflict_with_markers(self) -> None:  # @B-004-16
        new = GUIDE_BASE.replace("max 2", "max 4")
        plan = self.plan(blob(GUIDE_BASE), blob(new), blob(GUIDE_LOCAL), git_merge)
        self.assertEqual(plan.action, "conflict")
        assert plan.content is not None
        text = plan.content.decode("utf-8")
        self.assertIn("<<<<<<< local", text)
        self.assertIn(">>>>>>> v0.2.0", text)
        self.assertIn("max 3", text)
        self.assertIn("max 4", text)

    def test_row11_merge_tool_error_aborts(self) -> None:
        def broken(local: bytes, base: bytes, new: bytes) -> Tuple[bytes, int]:
            return b"", 255

        with self.assertRaises(template_sync.MergeError):
            self.plan(blob("a\n"), blob("b\n"), blob("c\n"), broken)

    def test_row12_binary_or_symlink_changed_on_both_sides_keeps_local(self) -> None:
        binary = template_sync.Blob(data=b"\x00\x01", mode=FILE)
        for base, new, local in (
            (binary, template_sync.Blob(data=b"\x00\x02", mode=FILE), template_sync.Blob(data=b"\x00\x03", mode=FILE)),
            (blob("a", LINK), blob("b", LINK), blob("c", LINK)),
        ):
            plan = self.plan(base, new, local)
            self.assertEqual((plan.action, plan.content), ("conflict", None))

    def test_exec_bit_change_alone_is_a_template_change(self) -> None:
        plan = self.plan(blob("#!/bin/sh\n"), blob("#!/bin/sh\n", EXEC), blob("#!/bin/sh\n"))
        self.assertEqual((plan.action, plan.mode), ("replace", EXEC))

    def test_merge_takes_the_target_mode(self) -> None:
        plan = self.plan(blob(GUIDE_BASE), blob(GUIDE_NEW, EXEC), blob(GUIDE_LOCAL), git_merge)
        self.assertEqual((plan.action, plan.mode), ("merge", EXEC))

    def test_crlf_file_merges_and_keeps_crlf(self) -> None:
        def crlf(text: str):
            return blob(text.replace("\n", "\r\n"))

        plan = self.plan(crlf(GUIDE_BASE), crlf(GUIDE_NEW), crlf(GUIDE_LOCAL), git_merge)
        self.assertEqual(plan.action, "merge")
        self.assertEqual(plan.content, crlf(GUIDE_LOCAL + "4. Release.\n").data)

    def test_binary_detection_reads_the_first_8_kib(self) -> None:
        self.assertTrue(template_sync.is_binary(template_sync.Blob(data=b"a\x00", mode=FILE)))
        self.assertFalse(template_sync.is_binary(template_sync.Blob(data=b"a" * 8192 + b"\x00", mode=FILE)))
        self.assertTrue(template_sync.is_binary(blob("target", LINK)))


# --------------------------------------------------------------------------- choose_target


class ChooseTargetTest(unittest.TestCase):
    def test_highest_semver_above_recorded(self) -> None:
        tags = ["v0.1.0", "v0.10.0", "v0.2.0", "v0.9.1", "latest", "v1.0", "v0.3.0-rc1"]
        self.assertEqual(template_sync.choose_target("v0.1.0", tags), "v0.10.0")

    def test_none_when_recorded_is_the_latest(self) -> None:
        self.assertIsNone(template_sync.choose_target("v0.2.0", ["v0.1.0", "v0.2.0"]))

    def test_recorded_tag_missing_is_an_error(self) -> None:
        with self.assertRaises(template_sync.TargetError) as ctx:
            template_sync.choose_target("v0.3.0", ["v0.1.0", "v0.2.0"])
        self.assertIn("release v0.3.0 is not published yet", str(ctx.exception))


# --------------------------------------------------------------------------- map rule


def _map(**groups: List[str]):
    full: Dict[str, List[str]] = {"shared": [], "starter": [], "example": [], "history": []}
    full.update(groups)
    return template_sync.parse_file_map({"schema": 1, "groups": full, "reset_on_onboard": []})


class MapRuleTest(unittest.TestCase):
    def test_target_map_decides_and_two_cases_need_manual_change(self) -> None:
        base_map = _map(shared=["Makefile", "docs/a.md", "docs/gone.md", "docs/moved.md"], starter=["AGENTS.md"])
        target_map = _map(shared=["Makefile", "docs/a.md", "docs/new.md"], starter=["AGENTS.md", "docs/moved.md",
                                                                                     "docs/start.md"])
        base_paths = ["Makefile", "docs/a.md", "docs/gone.md", "docs/moved.md", "AGENTS.md"]
        target_paths = ["Makefile", "docs/a.md", "docs/new.md", "docs/moved.md", "docs/start.md", "AGENTS.md"]
        planned, manual = template_sync.update_paths(base_map, target_map, base_paths, target_paths)
        # docs/gone.md left the target tree and the target map: its base group (shared) decides.
        self.assertEqual(planned, ["Makefile", "docs/a.md", "docs/gone.md", "docs/new.md"])
        self.assertEqual(manual, [
            "docs/moved.md: shared in the template before, starter now; compare it with the template by hand",
            "docs/start.md: a new starter file in the template; add it by hand if you want it",
        ])

    def test_starter_file_is_never_planned(self) -> None:  # @B-004-13
        m = _map(starter=["AGENTS.md"])
        planned, manual = template_sync.update_paths(m, m, ["AGENTS.md"], ["AGENTS.md"])
        self.assertEqual((planned, manual), ([], []))


# --------------------------------------------------------------------------- end to end (local repositories)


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
        "shared": [".ai/template-sync/files.json", "docs/guide.md", "docs/links.md", "docs/old.md",
                   "docs/unchanged.md", "docs/limit.md", "docs/added.md"],
        "starter": [".ai/template-sync/project.json", "AGENTS.md"],
        "example": [],
        "history": [],
    },
    "reset_on_onboard": [],
}, indent=2) + "\n"


def _init(path: str) -> None:
    os.makedirs(path)
    _git(path, "init", "-q", "-b", "master")
    _git(path, "config", "gc.auto", "0")
    _git(path, "config", "maintenance.auto", "false")
    _git(path, "config", "user.email", "t@example.com")
    _git(path, "config", "user.name", "t")


def _commit(path: str, message: str) -> None:
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "--allow-empty", "-m", message)


class DryRunTest(unittest.TestCase):
    """A template repository `tmpl-owner/tmpl-repo` with tags, and a product `acme/invoice-hub`."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = os.path.realpath(self._tmp.name)
        self.template = os.path.join(root, "template")
        self.product = os.path.join(root, "product")
        _init(self.template)
        base = {
            ".ai/template-sync/files.json": FILE_MAP,
            ".ai/template-sync/project.json": _project("tmpl-repo", "tmpl-owner/tmpl-repo", "v0.1.0", None),
            "AGENTS.md": "# tmpl-repo\nRules.\n",
            "docs/guide.md": GUIDE_BASE,
            "docs/links.md": "Issues: https://github.com/tmpl-owner/tmpl-repo/issues (XYZ-NN)\n",
            "docs/old.md": "old\n",
            "docs/unchanged.md": "same\n",
            "docs/limit.md": "limit 2\n",
        }
        _write(self.template, base)
        _commit(self.template, "v0.1.0")
        _git(self.template, "tag", "v0.1.0")
        # The product: the template at v0.1.0, onboarded, then changed by its owner.
        _init(self.product)
        product = dict(base)
        product[".ai/template-sync/project.json"] = _project(
            "invoice-hub", "acme/invoice-hub", "v0.1.0", {"repository": "tmpl-owner/tmpl-repo", "version": "v0.1.0"}
        )
        product["AGENTS.md"] = "# invoice-hub\nOur rules.\n"
        product["docs/guide.md"] = GUIDE_LOCAL
        product["docs/links.md"] = "Issues: https://github.com/acme/invoice-hub/issues (INV-NN)\n"
        product["docs/old.md"] = "old, with our note\n"
        product["docs/limit.md"] = "limit 3\n"
        _write(self.product, product)
        _commit(self.product, "onboarded")

    def release(self, tag: str, files: Dict[str, Optional[str]], extra_commits: int = 0) -> None:
        _write(self.template, files)
        _commit(self.template, tag)
        _git(self.template, "tag", tag)
        for number in range(extra_commits):
            _write(self.template, {"docs/unreleased.md": f"work {number}\n"})
            _commit(self.template, f"after {tag} {number}")

    def run_update(self, dry_run: bool = True) -> subprocess.CompletedProcess:
        env = {k: v for k, v in os.environ.items() if k not in ("DRY_RUN", "TEMPLATE_URL", "MAKEFLAGS")}
        env["TEMPLATE_URL"] = self.template
        if dry_run:
            env["DRY_RUN"] = "1"
        return subprocess.run([sys.executable, SCRIPT], cwd=self.product, env=env, capture_output=True, text=True)

    def assert_product_unchanged(self, head: str) -> None:
        self.assertEqual(_git(self.product, "status", "--porcelain"), "")
        self.assertEqual(_git(self.product, "rev-parse", "HEAD"), head)
        self.assertEqual(_git(self.product, "for-each-ref", "refs/heads"), _git(self.product, "for-each-ref",
                                                                                   "refs/heads/master"))

    def test_up_to_date(self) -> None:  # @B-004-12
        self.release("v0.2.0", {"docs/added.md": "new\n"}, extra_commits=5)
        _write(self.product, {".ai/template-sync/project.json": _project(
            "invoice-hub", "acme/invoice-hub", "v0.1.0", {"repository": "tmpl-owner/tmpl-repo", "version": "v0.2.0"}
        )})
        _commit(self.product, "recorded v0.2.0")
        head = _git(self.product, "rev-parse", "HEAD")
        result = self.run_update()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("up to date with v0.2.0", result.stdout)
        self.assert_product_unchanged(head)

    def test_dry_run_plan(self) -> None:  # @B-004-13, @B-004-14, @B-004-16, @B-004-17
        self.release("v0.2.0", {
            ".ai/template-sync/project.json": _project("tmpl-repo", "tmpl-owner/tmpl-repo", "v0.2.0", None),
            "AGENTS.md": "# tmpl-repo\nRules, changed.\n",
            "docs/guide.md": GUIDE_NEW,
            "docs/links.md": "Issues: https://github.com/tmpl-owner/tmpl-repo/issues (XYZ-NN) and pulls.\n",
            "docs/old.md": None,
            "docs/unchanged.md": None,
            "docs/limit.md": "limit 4\n",
            "docs/added.md": "added\n",
        })
        head = _git(self.product, "rev-parse", "HEAD")
        result = self.run_update()
        out = result.stdout
        self.assertEqual(result.returncode, 0, out + result.stderr)
        self.assertIn("Template update v0.1.0 -> v0.2.0 (dry run: no file changed)", out)
        update = template_update.compute_update(self.product, self.template)
        assert update is not None
        self.assertEqual((update.report["from_version"], update.report["to_version"]), ("v0.1.0", "v0.2.0"))
        plans = {p.path: p for p in update.plans}
        self.assertNotIn("AGENTS.md", plans)  # @B-004-13
        self.assertNotIn("AGENTS.md", out)
        self.assertEqual(plans["docs/guide.md"].action, "merge")  # @B-004-14
        self.assertEqual(plans["docs/guide.md"].content, (GUIDE_LOCAL + "4. Release.\n").encode())
        self.assertEqual(plans["docs/limit.md"].action, "conflict")  # @B-004-16
        assert plans["docs/limit.md"].content is not None
        self.assertIn(b"<<<<<<< local", plans["docs/limit.md"].content)
        self.assertEqual((plans["docs/old.md"].action, plans["docs/old.md"].content), ("conflict", None))
        self.assertEqual(plans["docs/unchanged.md"].action, "delete")  # @B-004-17
        self.assertEqual(plans["docs/added.md"].action, "add")
        # The identity rewrite: onboarding's own edits are no local change, so the template change applies.
        self.assertEqual(plans["docs/links.md"].action, "replace")
        self.assertEqual(plans["docs/links.md"].content,
                         b"Issues: https://github.com/acme/invoice-hub/issues (INV-NN) and pulls.\n")
        self.assertLess(out.index("Conflicts (2)"), out.index("Changed ("))
        self.assert_product_unchanged(head)

    def test_recorded_release_missing(self) -> None:
        _write(self.product, {".ai/template-sync/project.json": _project(
            "invoice-hub", "acme/invoice-hub", "v0.1.0", {"repository": "tmpl-owner/tmpl-repo", "version": "v0.3.0"}
        )})
        _commit(self.product, "recorded v0.3.0")
        result = self.run_update()
        self.assertEqual(result.returncode, 1)
        self.assertIn("release v0.3.0 is not published yet", result.stderr)

    def test_dirty_tree_is_refused(self) -> None:
        _write(self.product, {"docs/guide.md": "edited\n"})
        result = self.run_update()
        self.assertEqual(result.returncode, 1)
        self.assertIn("commit or discard", result.stderr)

    def test_proposal_without_origin_changes_nothing(self) -> None:
        self.release("v0.2.0", {"docs/added.md": "added\n"})
        head = _git(self.product, "rev-parse", "HEAD")
        result = self.run_update(dry_run=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("origin", result.stderr)
        self.assert_product_unchanged(head)

    def test_unreachable_template_names_the_url(self) -> None:
        env = {k: v for k, v in os.environ.items() if k not in ("DRY_RUN", "MAKEFLAGS")}
        env.update({"TEMPLATE_URL": os.path.join(self._tmp.name, "missing"), "DRY_RUN": "1"})
        result = subprocess.run([sys.executable, SCRIPT], cwd=self.product, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing", result.stderr)


if __name__ == "__main__":
    unittest.main()
