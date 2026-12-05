"""Tests for the file map in .ai/scripts/template_sync.py (stdlib unittest only).

Behavior @B-004-1; contract from ADR 0005 (file map, project identity).
"""

import importlib.util
import json
import os
import subprocess
import sys
import unittest
from typing import Dict

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPTS = os.path.join(REPO_ROOT, ".ai", "scripts")
MAP_FILE = os.path.join(REPO_ROOT, ".ai", "template-sync", "files.json")
PROJECT_FILE = os.path.join(REPO_ROOT, ".ai", "template-sync", "project.json")


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, filename))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


template_sync = _load("template_sync", "template_sync.py")
SHARED_QUESTIONS_FILE = os.path.join(REPO_ROOT, ".ai", "template-sync", "evals-shared.json")
with open(PROJECT_FILE, encoding="utf-8") as _handle:
    IN_TEMPLATE = json.load(_handle)["template"] is None


def _map(**groups: list) -> dict:
    full: Dict[str, list] = {"shared": [], "starter": [], "example": [], "history": []}
    full.update(groups)
    return {"schema": 1, "groups": full, "reset_on_onboard": []}


class ParseFileMapTest(unittest.TestCase):
    def test_valid_map_parses(self) -> None:
        parsed = template_sync.parse_file_map(_map(shared=["Makefile"], history=["docs/plans/"]))
        self.assertEqual(parsed["groups"]["history"], ["docs/plans/"])

    def test_wrong_schema_is_rejected(self) -> None:
        data = _map()
        data["schema"] = 2
        with self.assertRaises(template_sync.FileMapError):
            template_sync.parse_file_map(data)

    def test_unknown_group_is_rejected(self) -> None:
        data = _map()
        data["groups"]["vendored"] = ["x"]
        with self.assertRaises(template_sync.FileMapError) as ctx:
            template_sync.parse_file_map(data)
        self.assertIn("vendored", str(ctx.exception))

    def test_missing_group_is_rejected(self) -> None:
        data = _map()
        del data["groups"]["example"]
        with self.assertRaises(template_sync.FileMapError):
            template_sync.parse_file_map(data)

    def test_bad_entry_form_is_rejected(self) -> None:
        for bad in ["", "/abs", "./rel", "a/../b", "a//b", 3]:
            with self.subTest(entry=bad), self.assertRaises(template_sync.FileMapError):
                template_sync.parse_file_map(_map(shared=[bad]))

    def test_reset_entry_must_be_a_starter_file(self) -> None:
        data = _map(starter=["CHANGELOG.md"], shared=["Makefile"])
        data["reset_on_onboard"] = ["Makefile"]
        with self.assertRaises(template_sync.FileMapError) as ctx:
            template_sync.parse_file_map(data)
        self.assertIn("Makefile", str(ctx.exception))


class ResolveTest(unittest.TestCase):
    def test_longest_entry_wins(self) -> None:
        file_map = template_sync.parse_file_map(
            _map(history=["docs/plans/"], shared=["docs/plans/README.md", "docs/"])
        )
        self.assertEqual(template_sync.resolve_path("docs/plans/README.md", file_map).group, "shared")
        self.assertEqual(template_sync.resolve_path("docs/plans/PLAN-X-01.md", file_map).group, "history")
        self.assertEqual(template_sync.resolve_path("docs/sdlc.md", file_map).group, "shared")

    def test_exact_entry_does_not_match_as_prefix(self) -> None:
        file_map = template_sync.parse_file_map(_map(starter=["docs/ops"]))
        self.assertIsNone(template_sync.resolve_path("docs/ops/nightly.md", file_map).group)

    def test_folder_entry_needs_the_separator(self) -> None:
        file_map = template_sync.parse_file_map(_map(example=["packages/auth/"]))
        self.assertIsNone(template_sync.resolve_path("packages/authz/x.py", file_map).group)
        self.assertEqual(template_sync.resolve_path("packages/auth/AGENTS.md", file_map).group, "example")


class CheckPathsTest(unittest.TestCase):
    def test_unmapped_path_is_reported(self) -> None:
        file_map = template_sync.parse_file_map(_map(shared=["Makefile"]))
        report = template_sync.check_paths(["Makefile", ".ai/scripts/x.py"], file_map)
        self.assertFalse(report.ok)
        self.assertEqual(report.unmapped, [".ai/scripts/x.py"])
        self.assertEqual(report.ties, [])

    def test_tie_between_groups_is_reported(self) -> None:
        file_map = template_sync.parse_file_map(_map(shared=["docs/ops/"], starter=["docs/ops/"]))
        report = template_sync.check_paths(["docs/ops/nightly.md"], file_map)
        self.assertFalse(report.ok)
        self.assertEqual(report.ties, [("docs/ops/nightly.md", ("shared", "starter"))])
        self.assertEqual(report.unmapped, [])

    def test_all_mapped_is_ok_and_counts_groups(self) -> None:
        file_map = template_sync.parse_file_map(_map(shared=["a/"], history=["a/b/"]))
        report = template_sync.check_paths(["a/x", "a/b/y", "a/b/z"], file_map)
        self.assertTrue(report.ok)
        self.assertEqual(report.counts, {"shared": 1, "starter": 0, "example": 0, "history": 2})


class ParseProjectTest(unittest.TestCase):
    def _project(self) -> dict:
        return {
            "schema": 1,
            "identity": {
                "name": "my-product",
                "repository": "owner/my-product",
                "description": "A product.",
                "issue_prefix": "MP",
            },
            "version": "v0.0.0",
            "template": None,
        }

    def test_valid_template_project_parses(self) -> None:
        self.assertIsNone(template_sync.parse_project(self._project())["template"])

    def test_bad_identity_values_are_rejected(self) -> None:
        cases = {
            "name": "My Product",
            "repository": "no-slash",
            "description": "has `backtick`",
            "issue_prefix": "mp",
        }
        for key, value in cases.items():
            data = self._project()
            data["identity"][key] = value
            with self.subTest(key=key), self.assertRaises(template_sync.FileMapError):
                template_sync.parse_project(data)

    def test_bad_version_is_rejected(self) -> None:
        data = self._project()
        data["version"] = "1.0"
        with self.assertRaises(template_sync.FileMapError):
            template_sync.parse_project(data)

    def test_template_origin_is_validated(self) -> None:
        data = self._project()
        data["template"] = {"repository": "owner/template", "version": "v0.1.0"}
        self.assertEqual(template_sync.parse_project(data)["template"]["version"], "v0.1.0")
        data["template"] = {"repository": "owner/template", "version": "latest"}
        with self.assertRaises(template_sync.FileMapError):
            template_sync.parse_project(data)


@unittest.skipUnless(IN_TEMPLATE, "the file map gate runs in the template only; this repository is onboarded")
class RepositoryMapTest(unittest.TestCase):
    """The committed map covers this repository (the check-template gate in test form)."""

    def test_every_tracked_file_has_one_group(self) -> None:
        with open(MAP_FILE, encoding="utf-8") as handle:
            file_map = template_sync.parse_file_map(json.load(handle))
        listed = subprocess.run(
            ["git", "ls-files", "-z"], cwd=REPO_ROOT, check=True, capture_output=True
        ).stdout.decode("utf-8")
        paths = [p for p in listed.split("\0") if p]
        report = template_sync.check_paths(paths, file_map)
        self.assertEqual(report.unmapped, [])
        self.assertEqual(report.ties, [])

    def test_committed_project_is_the_template(self) -> None:
        with open(PROJECT_FILE, encoding="utf-8") as handle:
            project = template_sync.parse_project(json.load(handle))
        self.assertIsNone(project["template"])


def _question(item_id: str, domain: object) -> dict:
    return {"item_id": item_id, "intent": "q", "expected_domain": domain, "acceptable_domains": [],
            "category": "Keyword", "description": "d"}


class SharedQuestionsTest(unittest.TestCase):
    """check-template: min 2 shared eval questions per shared package."""

    def test_shared_packages_are_the_packages_whose_rules_file_is_shared(self) -> None:
        file_map = template_sync.parse_file_map(_map(
            shared=["packages/common/", "packages/kit/AGENTS.md", "packages/README.md"],
            example=["packages/auth/"],
        ))
        paths = ["packages/common/AGENTS.md", "packages/kit/AGENTS.md", "packages/auth/AGENTS.md",
                 "packages/common/x/AGENTS.md", "packages/README.md"]
        self.assertEqual(template_sync.shared_packages(file_map, paths), ["packages/common", "packages/kit"])

    def test_a_package_with_less_than_2_questions_is_reported(self) -> None:
        questions = [_question("Q-1", "packages/common"), _question("Q-2", "packages/common"),
                     _question("Q-3", "packages/kit"), _question("Q-4", None), _question("Q-5", "root")]
        gaps = template_sync.shared_question_gaps(questions, ["packages/common", "packages/kit", "packages/new"])
        self.assertEqual(gaps, [("packages/kit", 1), ("packages/new", 0)])

    def test_enough_questions_give_no_gap(self) -> None:
        questions = [_question(f"Q-{n}", "packages/common") for n in range(2)]
        self.assertEqual(template_sync.shared_question_gaps(questions, ["packages/common"]), [])

    def test_malformed_question_file_is_rejected(self) -> None:
        for data in ({"a": 1}, [{"item_id": "Q-1"}], [_question("Q-1", 3)]):
            with self.assertRaises(ValueError, msg=repr(data)):
                template_sync.parse_questions(data)

    @unittest.skipUnless(IN_TEMPLATE, "the shared questions are checked in the template only")
    def test_committed_shared_questions_cover_every_shared_package(self) -> None:  # @B-004-8
        with open(MAP_FILE, encoding="utf-8") as handle:
            file_map = template_sync.parse_file_map(json.load(handle))
        with open(SHARED_QUESTIONS_FILE, encoding="utf-8") as handle:
            questions = template_sync.parse_questions(json.load(handle))
        listed = subprocess.run(["git", "ls-files"], cwd=REPO_ROOT, check=True, capture_output=True, text=True)
        packages = template_sync.shared_packages(file_map, listed.stdout.splitlines())
        self.assertEqual(packages, ["packages/agent-evals", "packages/common", "packages/context-router"])
        self.assertEqual(template_sync.shared_question_gaps(questions, packages), [])


class CheckTemplateScriptTest(unittest.TestCase):
    """The command shell: SKIP in a product repository."""

    def test_prints_skip_when_template_is_set(self) -> None:
        check_template = _load("check_template", "check-template.py")
        project = {
            "schema": 1,
            "identity": {"name": "pp", "repository": "o/pp", "description": "d", "issue_prefix": "PP"},
            "version": "v0.0.0",
            "template": {"repository": "o/t", "version": "v0.1.0"},
        }
        self.assertTrue(check_template.is_product(template_sync.parse_project(project)))


if __name__ == "__main__":
    unittest.main()
