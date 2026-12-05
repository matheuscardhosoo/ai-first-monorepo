"""Tests for `make onboard` (.ai/scripts/onboard.py) and its pure core in template_sync.py.

Behaviors @B-004-4, @B-004-5, @B-004-7, @B-004-9, @B-004-10. The end-to-end tests copy the
tracked files of this repository into a temporary git repository and onboard that copy; the
real checkout is never touched.
"""

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from typing import Dict, List, Optional

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPTS = os.path.join(REPO_ROOT, ".ai", "scripts")
ANSWER_VARS = ("NAME", "OWNER", "DESCRIPTION", "PREFIX", "PREVIEW")
PROJECT_FILE = os.path.join(REPO_ROOT, ".ai", "template-sync", "project.json")
ANSWERS = {"NAME": "invoice-hub", "OWNER": "acme", "DESCRIPTION": "Invoices for small shops.", "PREFIX": "XYZ"}


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, filename))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


template_sync = _load("template_sync", "template_sync.py")
onboard = _load("onboard", "onboard.py")
with open(PROJECT_FILE, encoding="utf-8") as _handle:
    PROJECT = json.load(_handle)
IN_TEMPLATE = PROJECT["template"] is None


def _git(cwd: str, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _map(reset: Optional[List[str]] = None, **groups: List[str]) -> dict:
    full: Dict[str, List[str]] = {"shared": [], "starter": [], "example": [], "history": []}
    full.update(groups)
    return {"schema": 1, "groups": full, "reset_on_onboard": reset or []}


# --------------------------------------------------------------------------- pure core


class PlanOnboardingTest(unittest.TestCase):
    def setUp(self) -> None:
        self.file_map = template_sync.parse_file_map(
            _map(
                reset=["CHANGELOG.md"],
                shared=["Makefile", "docs/plans/README.md"],
                starter=["CHANGELOG.md", "AGENTS.md"],
                example=["packages/auth/"],
                history=["docs/plans/", "docs/rca/"],
            )
        )
        self.answers = template_sync.validate_answers(
            {"name": "invoice-hub", "owner": "acme", "description": "Invoices.", "prefix": "XYZ"}
        )

    def test_deletes_example_and_history_but_keeps_folder_readme(self) -> None:
        paths = [
            "Makefile",
            "AGENTS.md",
            "CHANGELOG.md",
            "packages/auth/a.py",
            "packages/auth/tests/test_a.py",
            "docs/plans/README.md",
            "docs/plans/PLAN-XYZ-1-01.md",
            "docs/rca/README.md",
            "docs/rca/sub/README.md",
            "docs/rca/INC-1.md",
        ]
        plan = template_sync.plan_onboarding(self.file_map, paths, self.answers)
        self.assertEqual(
            plan.delete,
            [
                "docs/plans/PLAN-XYZ-1-01.md",
                "docs/rca/INC-1.md",
                "docs/rca/sub/README.md",
                "packages/auth/a.py",
                "packages/auth/tests/test_a.py",
            ],
        )
        self.assertEqual(plan.rewrite, [])
        self.assertEqual(plan.reset, ["CHANGELOG.md"])

    def test_unmapped_path_is_kept(self) -> None:
        plan = template_sync.plan_onboarding(self.file_map, ["notes.txt", "packages/auth/a.py"], self.answers)
        self.assertEqual(plan.delete, ["packages/auth/a.py"])

    def test_reset_lists_only_present_paths(self) -> None:
        plan = template_sync.plan_onboarding(self.file_map, ["Makefile"], self.answers)
        self.assertEqual(plan.reset, [])


    def test_rewrite_lists_changed_shared_and_starter_text_files(self) -> None:  # @B-004-6
        template = template_sync.Identity(
            name="tmpl", repository="someone/tmpl", description="The template.", issue_prefix="TPL"
        )
        texts = {
            "Makefile": "# see TPL-NN and https://github.com/someone/tmpl/issues\n",
            "AGENTS.md": "# tmpl\n\nThe template.\n",
            "docs/plans/README.md": "# no identity here\n",
            "CHANGELOG.md": "- TPL-1: reset, not rewritten\n",
            "packages/auth/a.py": "# TPL-NN deleted, not rewritten\n",
        }
        plan = template_sync.plan_onboarding(self.file_map, list(texts), self.answers, texts=texts, template=template)
        self.assertEqual(plan.rewrite, ["AGENTS.md", "Makefile"])
        self.assertEqual(plan.rewritten["Makefile"], "# see XYZ-NN and https://github.com/acme/invoice-hub/issues\n")
        self.assertEqual(plan.rewritten["AGENTS.md"], "# invoice-hub\n\nInvoices.\n")


class ChangelogStartTest(unittest.TestCase):
    def test_start_changelog_has_an_empty_unreleased_section_and_the_template_version(self) -> None:
        text = template_sync.changelog_start("someone/tmpl", "v1.2.3")
        self.assertIn("Started from template someone/tmpl v1.2.3.", text)
        self.assertTrue(text.rstrip().endswith("## [Unreleased]"), text)


class ValidateAnswersTest(unittest.TestCase):
    def good(self) -> Dict[str, Optional[str]]:
        return {"name": "invoice-hub", "owner": "acme", "description": "Invoices.", "prefix": "XYZ"}

    def test_valid_answers_pass(self) -> None:
        answers = template_sync.validate_answers(self.good())
        self.assertEqual(answers["name"], "invoice-hub")
        self.assertEqual(answers["prefix"], "XYZ")

    def test_missing_value_is_required(self) -> None:
        for field in ("name", "owner", "description", "prefix"):
            for empty in (None, "", "   "):
                raw = self.good()
                raw[field] = empty
                with self.assertRaises(template_sync.OnboardingError) as ctx:
                    template_sync.validate_answers(raw)
                self.assertIn(f"{field} is required", str(ctx.exception))

    def test_invalid_values_fail_with_the_spec_regexes(self) -> None:
        cases = {
            "name": ["Invoice", "a", "-x", "x" * 101],
            "owner": ["-acme", "a" * 40, "ac me"],
            "description": ["has `code`", "two\nlines", "x" * 201],
            "prefix": ["xyz", "X", "1AB", "ABCDEFGHIJK"],
        }
        for field, values in cases.items():
            for value in values:
                raw = self.good()
                raw[field] = value
                with self.assertRaises(template_sync.OnboardingError, msg=f"{field}={value!r}") as ctx:
                    template_sync.validate_answers(raw)
                self.assertIn(field, str(ctx.exception))

    def test_every_problem_is_listed(self) -> None:
        with self.assertRaises(template_sync.OnboardingError) as ctx:
            template_sync.validate_answers({"name": None, "owner": None, "description": None, "prefix": "x"})
        message = str(ctx.exception)
        for part in ("name is required", "owner is required", "description is required", "prefix"):
            self.assertIn(part, message)


class OnboardedProjectTest(unittest.TestCase):
    def test_records_template_origin_and_new_identity(self) -> None:
        project = template_sync.parse_project(
            {
                "schema": 1,
                "identity": {
                    "name": "tmpl",
                    "repository": "someone/tmpl",
                    "description": "The template.",
                    "issue_prefix": "TPL",
                },
                "version": "v1.2.3",
                "template": None,
            }
        )
        answers = template_sync.validate_answers(
            {"name": "invoice-hub", "owner": "acme", "description": "Invoices.", "prefix": "XYZ"}
        )
        result = template_sync.onboarded_project(project, answers)
        self.assertEqual(result["template"], {"repository": "someone/tmpl", "version": "v1.2.3"})
        self.assertEqual(result["identity"]["repository"], "acme/invoice-hub")
        self.assertEqual(result["identity"]["issue_prefix"], "XYZ")
        self.assertEqual(result["identity"]["description"], "Invoices.")
        # The result is a valid product project.json.
        self.assertIsNotNone(template_sync.parse_project(dict(result))["template"])


# --------------------------------------------------------------------------- end to end on a copy


@unittest.skipUnless(IN_TEMPLATE, "onboarding runs only on a copy of the template; this repository is onboarded")
class OnboardCopyTest(unittest.TestCase):
    """Each test copies a committed copy of this repository's tracked (and new, unignored) files."""

    pristine = ""
    _tmp: Optional[tempfile.TemporaryDirectory] = None

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.pristine = os.path.join(os.path.realpath(cls._tmp.name), "pristine")
        os.makedirs(cls.pristine)
        out = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
        ).stdout.decode("utf-8")
        for rel in sorted({p for p in out.split("\0") if p}):
            src = os.path.join(REPO_ROOT, rel)
            dst = os.path.join(cls.pristine, rel)
            if os.path.islink(src):  # keep links as links, like a clone (.claude/skills)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                os.symlink(os.readlink(src), dst)
            elif os.path.isfile(src):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)  # keeps the exec bit of scripts
        _git(cls.pristine, "init", "-q", "-b", "master")
        # No background gc or maintenance: it would repack objects while setUp copies the repository.
        _git(cls.pristine, "config", "gc.auto", "0")
        _git(cls.pristine, "config", "maintenance.auto", "false")
        _git(cls.pristine, "add", "-A")
        _git(cls.pristine, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "copy")
        # Like a repository made with the template button: an `origin` that holds `master`.
        origin = os.path.join(os.path.realpath(cls._tmp.name), "origin.git")
        _git(cls.pristine, "clone", "-q", "--bare", cls.pristine, origin)
        _git(cls.pristine, "remote", "add", "origin", origin)
        _git(cls.pristine, "fetch", "-q", "origin")

    @classmethod
    def tearDownClass(cls) -> None:
        if cls._tmp is not None:
            cls._tmp.cleanup()

    def setUp(self) -> None:
        self._case = tempfile.TemporaryDirectory()
        self.repo = os.path.join(os.path.realpath(self._case.name), "repo")
        shutil.copytree(self.pristine, self.repo, symlinks=True)
        _git(self.repo, "config", "user.email", "t@example.com")
        _git(self.repo, "config", "user.name", "t")
        self.head = _git(self.repo, "rev-parse", "HEAD")

    def tearDown(self) -> None:
        self._case.cleanup()

    def run_onboard(self, answers: Dict[str, str], use_make: bool = False) -> subprocess.CompletedProcess:
        env = {k: v for k, v in os.environ.items() if k not in ANSWER_VARS and k != "MAKEFLAGS"}
        if use_make:
            cmd = ["make", "-s", "onboard"] + [f"{k}={v}" for k, v in answers.items()]
        else:
            cmd = [sys.executable, ".ai/scripts/onboard.py"]
            env.update(answers)
        return subprocess.run(cmd, cwd=self.repo, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)

    def assert_unchanged(self) -> None:
        self.assertEqual(_git(self.repo, "status", "--porcelain"), "")
        self.assertEqual(_git(self.repo, "rev-parse", "HEAD"), self.head)

    def exists(self, rel: str) -> bool:
        return os.path.exists(os.path.join(self.repo, rel))

    def history_entries(self) -> List[str]:
        with open(os.path.join(self.repo, ".ai", "template-sync", "files.json"), encoding="utf-8") as f:
            return json.load(f)["groups"]["history"]

    def onboard_in_process(self, fail: str = "") -> "tuple[int, List[List[str]], str, str]":
        """Run onboarding in this process with the finish steps recorded, not run."""
        calls: List[List[str]] = []

        def run_cmd(cmd: List[str]) -> int:
            calls.append(cmd)
            return 2 if " ".join(cmd) == fail else 0

        out, err = io.StringIO(), io.StringIO()
        code = onboard.run(self.repo, dict(ANSWERS), interactive=False, out=out, err=err, run_cmd=run_cmd)
        return code, calls, out.getvalue(), err.getvalue()

    def test_apply_removes_examples_and_history(self) -> None:  # @B-004-4
        code, _, out, err = self.onboard_in_process()
        self.assertEqual(code, 0, out + err)
        for gone in ("apps/web", "apps/api-gateway", "packages/auth", "packages/database"):
            self.assertFalse(self.exists(gone), gone)
        for kept in ("packages/common", "packages/context-router", "packages/agent-evals"):
            self.assertTrue(self.exists(kept), kept)
        for entry in self.history_entries():
            folder = os.path.join(self.repo, entry)
            files = [
                os.path.relpath(os.path.join(d, f), folder) for d, _, names in os.walk(folder) for f in names
            ]
            self.assertEqual(files, ["README.md"], entry)
        with open(os.path.join(self.repo, ".ai", "template-sync", "project.json"), encoding="utf-8") as f:
            project = json.load(f)
        self.assertEqual(project["identity"]["repository"], "acme/invoice-hub")
        self.assertEqual(
            project["template"], {"repository": PROJECT["identity"]["repository"], "version": PROJECT["version"]}
        )

    def test_full_onboarding_asks_nothing_and_ends_green(self) -> None:  # @B-004-6, @B-004-8
        answers = {"NAME": "invoice-hub", "OWNER": "acme", "DESCRIPTION": "Invoices for small shops.", "PREFIX": "INV"}
        result = self.run_onboard(answers, use_make=True)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output[-4000:])
        for hint in onboard.HINTS.values():  # no question asked
            self.assertNotIn(hint, output)
        self.assertIn("verify: all gates passed", output)
        self.assertIn("branch protection", result.stdout)
        # @B-004-6: no template repository link left, except links pinned to a template release.
        template_repo = PROJECT["identity"]["repository"]
        left = []
        for top in ("README.md", "AGENTS.md", "docs"):
            full = os.path.join(self.repo, top)
            files = [full] if os.path.isfile(full) else [os.path.join(d, f) for d, _, fs in os.walk(full) for f in fs]
            for path in files:
                with open(path, encoding="utf-8", errors="replace") as f:
                    for number, line in enumerate(f, 1):
                        if template_repo in line and "/blob/v" not in line:
                            left.append(f"{os.path.relpath(path, self.repo)}:{number}")
        self.assertEqual(left, [])
        with open(os.path.join(self.repo, "docs", "index.md"), encoding="utf-8") as f:
            self.assertIn("https://github.com/acme/invoice-hub/blob/master/AGENTS.md", f.read())
        with open(os.path.join(self.repo, ".github", "ISSUE_TEMPLATE", "agent-task.yml"), encoding="utf-8") as f:
            self.assertIn('title: "INV-NN: "', f.read())
        with open(os.path.join(self.repo, ".ai", "template-sync", "project.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["template"]["version"], PROJECT["version"])
        with open(os.path.join(self.repo, "packages", "agent-evals", "expected.json"), encoding="utf-8") as f:
            golden = json.load(f)
        with open(os.path.join(self.repo, ".ai", "template-sync", "evals-shared.json"), encoding="utf-8") as f:
            shared_ids = {q["item_id"] for q in json.load(f)}
        self.assertGreater(len(shared_ids), 0)
        self.assertEqual(set(golden), shared_ids)  # the golden ranks now hold the shared questions only

    def test_preview_changes_nothing(self) -> None:  # @B-004-5
        result = self.run_onboard({**ANSWERS, "PREVIEW": "1"}, use_make=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        file_map = template_sync.parse_file_map(json.loads(_git(self.repo, "show", "HEAD:.ai/template-sync/files.json")))
        paths = _git(self.repo, "ls-files").splitlines()
        expected = template_sync.plan_onboarding(file_map, paths, template_sync.validate_answers(
            {"name": "invoice-hub", "owner": "acme", "description": "x", "prefix": "XYZ"}
        )).delete
        self.assertGreater(len(expected), 20)
        listed = {line.strip()[2:] for line in result.stdout.splitlines() if line.strip().startswith("- ")}
        self.assertEqual(set(expected) - listed, set())
        self.assertIn(f"Delete ({len(expected)} files)", result.stdout)
        self.assert_unchanged()

    def test_missing_name_without_terminal(self) -> None:  # @B-004-7
        answers = {k: v for k, v in ANSWERS.items() if k != "NAME"}
        result = self.run_onboard(answers)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("name is required", result.stderr)
        self.assert_unchanged()

    def test_finish_steps_run_in_order_then_host_steps_print(self) -> None:  # @B-004-8
        code, calls, out, err = self.onboard_in_process()
        self.assertEqual(code, 0, out + err)
        self.assertEqual(calls, [["make", "index-context"], ["make", "eval-accept"], ["make", "verify"]])
        for step in ("ready", "branch protection", "merge style"):
            self.assertIn(step, out)
        with open(os.path.join(self.repo, "packages", "agent-evals", "datasets-product.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), [])
        with open(os.path.join(self.repo, "CHANGELOG.md"), encoding="utf-8") as f:
            self.assertIn(f"Started from template {PROJECT['identity']['repository']} {PROJECT['version']}.", f.read())

    def test_failed_finish_step_stops_and_names_it(self) -> None:
        code, calls, out, err = self.onboard_in_process(fail="make eval-accept")
        self.assertEqual(code, 1)
        self.assertEqual(calls, [["make", "index-context"], ["make", "eval-accept"]])
        self.assertIn("make eval-accept failed", err)
        self.assertNotIn("branch protection", out)

    def test_second_run_keeps_owner_work(self) -> None:  # @B-004-9
        self.assertEqual(self.onboard_in_process()[0], 0)
        for rel in ("packages/billing/AGENTS.md", "docs/epics/EPIC-001.md"):
            os.makedirs(os.path.dirname(os.path.join(self.repo, rel)), exist_ok=True)
            with open(os.path.join(self.repo, rel), "w", encoding="utf-8") as f:
                f.write("# owner work\n")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", "onboarded, then owner work")
        self.head = _git(self.repo, "rev-parse", "HEAD")
        result = self.run_onboard(ANSWERS)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("already onboarded", result.stdout)
        self.assertTrue(self.exists("packages/billing/AGENTS.md"))
        self.assertTrue(self.exists("docs/epics/EPIC-001.md"))
        self.assert_unchanged()

    def test_dirty_tree_refused(self) -> None:  # @B-004-10
        with open(os.path.join(self.repo, "README.md"), "a", encoding="utf-8") as f:
            f.write("\nlocal edit\n")
        result = self.run_onboard(ANSWERS)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("commit or discard", result.stderr)
        self.assertEqual(_git(self.repo, "status", "--porcelain"), "M README.md")
        self.assertTrue(self.exists("packages/auth"))

    def test_failure_after_apply_started_prints_undo(self) -> None:
        calls = []

        def failing_remove(path: str) -> None:
            calls.append(path)
            if len(calls) == 2:
                raise OSError("disk full")
            os.remove(path)

        out, err = io.StringIO(), io.StringIO()
        env = dict(ANSWERS)
        code = onboard.run(
            self.repo, env, interactive=False, out=out, err=err, remove=failing_remove, run_cmd=lambda cmd: 0
        )
        self.assertEqual(code, 1)
        self.assertIn("disk full", err.getvalue())
        self.assertIn("git restore . && git clean -fd", err.getvalue())


if __name__ == "__main__":
    unittest.main()
