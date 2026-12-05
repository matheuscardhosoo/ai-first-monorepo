"""Tests for the release readiness decision in .ai/scripts/template_sync.py (stdlib unittest only).

Behavior @B-004-2: a release is drafted only from a green master. The decision reads only the
workflow runs of the origin/master HEAD commit (SPEC-004 section 4, "release-check reads an old green run").
"""

import importlib.util
import os
import sys
import unittest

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

HEAD = "a" * 40
OLD = "b" * 40


def _run(name: str = "Build & Test", status: str = "completed", conclusion: str = "success", sha: str = HEAD) -> dict:
    return {"name": name, "status": status, "conclusion": conclusion, "headSha": sha}


class ReleaseReadinessTest(unittest.TestCase):
    def test_all_runs_green_and_check_passes_allows_release(self) -> None:
        decision = template_sync.release_readiness(HEAD, [_run(), _run(name="pages")], True)
        self.assertTrue(decision.ok)
        self.assertEqual(decision.reasons, [])

    def test_failing_run_refuses(self) -> None:
        decision = template_sync.release_readiness(HEAD, [_run(), _run(name="lint", conclusion="failure")], True)
        self.assertFalse(decision.ok)
        self.assertTrue(any("lint" in r and "failure" in r for r in decision.reasons))

    def test_running_run_refuses(self) -> None:
        decision = template_sync.release_readiness(HEAD, [_run(status="in_progress", conclusion="")], True)
        self.assertFalse(decision.ok)
        self.assertTrue(any("in_progress" in r for r in decision.reasons))

    def test_missing_run_refuses(self) -> None:
        decision = template_sync.release_readiness(HEAD, [], True)
        self.assertFalse(decision.ok)
        self.assertTrue(any("no workflow run" in r for r in decision.reasons))

    def test_old_green_run_does_not_count(self) -> None:
        decision = template_sync.release_readiness(HEAD, [_run(sha=OLD)], True)
        self.assertFalse(decision.ok)
        self.assertTrue(any("no workflow run" in r for r in decision.reasons))

    def test_skipped_or_cancelled_conclusion_refuses(self) -> None:
        for conclusion in ("cancelled", "skipped", "neutral", "timed_out"):
            with self.subTest(conclusion=conclusion):
                decision = template_sync.release_readiness(HEAD, [_run(conclusion=conclusion)], True)
                self.assertFalse(decision.ok)

    def test_failing_check_template_refuses(self) -> None:
        decision = template_sync.release_readiness(HEAD, [_run()], False)
        self.assertFalse(decision.ok)
        self.assertTrue(any("check-template" in r for r in decision.reasons))

    def test_empty_head_refuses(self) -> None:
        decision = template_sync.release_readiness("", [_run(sha="")], True)
        self.assertFalse(decision.ok)


if __name__ == "__main__":
    unittest.main()
