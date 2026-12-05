"""Tests for .ai/scripts/nightly-queue.py (stdlib unittest only, no network).

GitHub and git reads are injected as plain data and a read_plan function.
"""

import datetime as dt
import importlib.util
import os
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "nightly-queue.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("nightly_queue", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


nightly_queue = _load_module()
P = nightly_queue.ISSUE_PREFIX

NOW = dt.datetime(2026, 12, 5, 6, 45, tzinfo=dt.timezone.utc)


def _iso(minutes_ago):
    return (NOW - dt.timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _issue(number, aif, title="Do a thing", body="", labels=("ready",)):
    return {
        "number": number,
        "title": f"{P}-{aif}: {title}",
        "body": body,
        "labels": [{"name": name} for name in labels],
    }


def _plan(status="in_progress", checkpoint_minutes_ago=None, resume_count=None,
          locked=(), extra_body=""):
    lines = ["---", 'plan_id: "PLAN-X-01"', f'status: "{status}"']
    if checkpoint_minutes_ago is not None:
        lines.append(f'last_checkpoint: "{_iso(checkpoint_minutes_ago)}"')
    if resume_count is not None:
        lines.append(f"resume_count: {resume_count}")
    lines.append("locked_files:")
    for path in locked:
        lines.extend([f'  - path: "{path}"', '    mode: "exclusive"'])
    lines.extend(["---", "", "# Plan", extra_body])
    return "\n".join(lines) + "\n"


def _files_body(*paths):
    return "## Scope\n" + "\n".join(f"1. Edit `{p}`." for p in paths) + "\n"


class Fixture:
    """Collects issues, branches, PRs and plans, then runs build_queue."""

    def __init__(self):
        self.issues = []
        self.pulls = []
        self.heads = set()
        self.plans = {}

    def add(self, issue, branch=None, plan=None, pr_base=None):
        self.issues.append(issue)
        if branch:
            self.heads.add(branch)
            if plan is not None:
                self.plans[branch] = plan
            if pr_base:
                self.pulls.append({"number": 900 + issue["number"],
                                   "head": {"ref": branch}, "base": {"ref": pr_base}})
        return self

    def read_plan(self, branch, plan_id):
        return self.plans.get(branch)

    def run(self, cap=6):
        return nightly_queue.build_queue(self.issues, self.pulls, self.heads,
                                         self.read_plan, NOW, cap=cap)


def _by_issue(queue):
    return {entry["issue"]: entry for entry in queue}


class StateTest(unittest.TestCase):
    def _state(self, branch=None, plan=None, labels=("ready",)):
        fx = Fixture().add(_issue(10, 40, labels=labels), branch=branch, plan=plan)
        return fx.run()[0]

    def test_no_branch_is_new(self):
        entry = self._state()
        self.assertEqual(entry["state"], "NEW")
        self.assertEqual(entry["branch"], f"{P.lower()}-40-do-a-thing")
        self.assertTrue(entry["reason"])

    def test_recent_checkpoint_is_live(self):
        entry = self._state(f"{P.lower()}-40-x", _plan(checkpoint_minutes_ago=10))
        self.assertEqual(entry["state"], "LIVE")
        self.assertIsNone(entry["order"])

    def test_old_checkpoint_is_stalled(self):
        entry = self._state(f"{P.lower()}-40-x", _plan(checkpoint_minutes_ago=45, resume_count=1))
        self.assertEqual(entry["state"], "STALLED")
        self.assertEqual(entry["order"], 1)
        self.assertEqual(entry["branch"], f"{P.lower()}-40-x")

    def test_branch_without_plan_is_stalled(self):
        entry = self._state(f"{P.lower()}-40-x", None)
        self.assertEqual(entry["state"], "STALLED")

    def test_completed_plan_is_done(self):
        entry = self._state(f"{P.lower()}-40-x", _plan(status="completed"))
        self.assertEqual(entry["state"], "DONE")
        self.assertIsNone(entry["order"])

    def test_failed_plan_is_failed(self):
        entry = self._state(f"{P.lower()}-40-x", _plan(status="failed"))
        self.assertEqual(entry["state"], "FAILED")
        self.assertIsNone(entry["order"])

    def test_resume_count_three_needs_human(self):
        entry = self._state(f"{P.lower()}-40-x", _plan(checkpoint_minutes_ago=90, resume_count=3))
        self.assertEqual(entry["state"], "NEEDS-HUMAN")
        self.assertIsNone(entry["order"])
        self.assertIn("resume", entry["reason"])

    def test_resume_count_two_still_resumes(self):
        entry = self._state(f"{P.lower()}-40-x", _plan(checkpoint_minutes_ago=90, resume_count=2))
        self.assertEqual(entry["state"], "STALLED")

    def test_needs_human_label(self):
        entry = self._state(labels=("ready", "needs-human"))
        self.assertEqual(entry["state"], "NEEDS-HUMAN")

    def test_output_fields(self):
        entry = self._state()
        self.assertEqual(set(entry), {"issue", "id", "state", "branch", "base", "order", "reason"})
        self.assertEqual(entry["id"], f"{P}-40")

    def test_pull_requests_in_issue_list_are_ignored(self):
        fx = Fixture()
        pr_like = _issue(11, 41)
        pr_like["pull_request"] = {"url": "x"}
        fx.add(_issue(10, 40)).add(pr_like)
        self.assertEqual([e["issue"] for e in fx.run()], [10])


class OrderTest(unittest.TestCase):
    def test_open_loop_ordered_before_new(self):
        # @B-003-12: issue 40 has an open loop at round 2, issue 41 is NEW.
        rounds = ("## Review rounds\n"
                  "- round 1 · MRS 70.0 · FIX · F1 open, F2 open\n"
                  "- round 2 · MRS 82.5 · FIX · F1 fixed, F2 open\n")
        fx = Fixture()
        fx.add(_issue(41, 41))
        fx.add(_issue(40, 40), branch=f"{P.lower()}-40-x",
               plan=_plan(status="completed", extra_body=rounds), pr_base="master")
        q = _by_issue(fx.run())
        self.assertEqual(q[40]["state"], "LOOP-OPEN")
        self.assertEqual(q[40]["order"], 1)
        self.assertEqual(q[41]["order"], 2)

    def test_finished_loop_is_done(self):
        rounds = "## Review rounds\n- round 1 · MRS 95.0 · READY · F1 fixed\n"
        fx = Fixture().add(_issue(40, 40), branch=f"{P.lower()}-40-x",
                           plan=_plan(status="completed", extra_body=rounds), pr_base="master")
        self.assertEqual(fx.run()[0]["state"], "DONE")

    def test_stalled_before_new(self):
        fx = Fixture()
        fx.add(_issue(5, 5))
        fx.add(_issue(40, 40), branch=f"{P.lower()}-40-x", plan=_plan(checkpoint_minutes_ago=60))
        q = _by_issue(fx.run())
        self.assertLess(q[40]["order"], q[5]["order"])

    def test_dependency_depends_on_hash(self):
        fx = Fixture()
        fx.add(_issue(10, 30, body="Depends on #12."))
        fx.add(_issue(12, 31))
        q = _by_issue(fx.run())
        self.assertLess(q[12]["order"], q[10]["order"])
        self.assertEqual(q[10]["base"], q[12]["branch"])

    def test_dependency_after_hash(self):
        fx = Fixture()
        fx.add(_issue(10, 30, body="Run this after #12 merges."))
        fx.add(_issue(12, 31))
        q = _by_issue(fx.run())
        self.assertLess(q[12]["order"], q[10]["order"])

    def test_dependency_by_aif_id(self):
        fx = Fixture()
        fx.add(_issue(10, 30, body=f"Depends on {P}-31 and {P}-99."))
        fx.add(_issue(12, 31))
        q = _by_issue(fx.run())
        self.assertLess(q[12]["order"], q[10]["order"])

    def test_dependency_list(self):
        fx = Fixture()
        fx.add(_issue(10, 30, body="Depends on #12, #13."))
        fx.add(_issue(13, 32))
        fx.add(_issue(12, 31))
        q = _by_issue(fx.run())
        # Both dependencies are picked on separate master-based branches. One branch
        # cannot hold both, so the dependent issue waits until one of them merges.
        self.assertIsNotNone(q[12]["order"])
        self.assertIsNotNone(q[13]["order"])
        self.assertIsNone(q[10]["order"])
        self.assertIn("different stacks", q[10]["reason"])

    def test_dependency_list_on_one_stack(self):
        fx = Fixture()
        fx.add(_issue(10, 30, body="Depends on #12 and #13."))
        fx.add(_issue(13, 32, body="Depends on #12."))
        fx.add(_issue(12, 31))
        q = _by_issue(fx.run())
        self.assertEqual([q[12]["order"], q[13]["order"]], [1, 2])
        self.assertIsNone(q[10]["order"])  # would be depth 3
        self.assertIn("depth", q[10]["reason"])

    def test_dependency_on_closed_issue_is_ignored(self):
        fx = Fixture().add(_issue(10, 30, body="Depends on #3."))
        entry = fx.run()[0]
        self.assertEqual(entry["order"], 1)
        self.assertEqual(entry["base"], "master")

    def test_no_dependency_orders_by_issue_number(self):
        fx = Fixture()
        fx.add(_issue(20, 2)).add(_issue(10, 1))
        q = _by_issue(fx.run())
        self.assertEqual((q[10]["order"], q[20]["order"]), (1, 2))

    def test_cap_six(self):
        fx = Fixture()
        for n in range(1, 9):
            fx.add(_issue(n, n))
        q = _by_issue(fx.run())
        ordered = [e for e in q.values() if e["order"] is not None]
        self.assertEqual(len(ordered), 6)
        self.assertIsNone(q[7]["order"])
        self.assertIn("cap", q[7]["reason"])


class BaseTest(unittest.TestCase):
    def test_shared_generated_files_do_not_stack(self):
        # @B-003-11: 2 ready issues that only share generated index files.
        fx = Fixture()
        fx.add(_issue(10, 30, body=_files_body("INDEX.json", "MAP.md", "packages/a/x.py")))
        fx.add(_issue(11, 31, body=_files_body("INDEX.json", "MAP.md", "packages/b/y.py")))
        q = _by_issue(fx.run())
        self.assertEqual(q[10]["base"], "master")
        self.assertEqual(q[11]["base"], "master")

    def test_real_shared_file_stacks(self):
        fx = Fixture()
        fx.add(_issue(10, 30, body=_files_body("Makefile", "packages/a/x.py")))
        fx.add(_issue(11, 31, body=_files_body("Makefile")))
        q = _by_issue(fx.run())
        self.assertEqual(q[10]["base"], "master")
        self.assertEqual(q[11]["base"], q[10]["branch"])
        self.assertIn("Makefile", q[11]["reason"])

    def test_plan_locked_files_used_for_existing_branch(self):
        fx = Fixture()
        fx.add(_issue(10, 30), branch=f"{P.lower()}-30-x",
               plan=_plan(checkpoint_minutes_ago=60, locked=["packages/a/x.py"]))
        fx.add(_issue(11, 31, body=_files_body("packages/a/x.py")))
        q = _by_issue(fx.run())
        self.assertEqual(q[11]["base"], f"{P.lower()}-30-x")

    def test_existing_pr_keeps_its_base(self):
        fx = Fixture().add(_issue(10, 30), branch=f"{P.lower()}-30-x",
                           plan=_plan(checkpoint_minutes_ago=60), pr_base=f"{P.lower()}-29-y")
        self.assertEqual(fx.run()[0]["base"], f"{P.lower()}-29-y")

    def test_stack_depth_limited_to_two(self):
        fx = Fixture()
        fx.add(_issue(10, 30, body=_files_body("Makefile")))
        fx.add(_issue(11, 31, body=_files_body("Makefile")))
        fx.add(_issue(12, 32, body=_files_body("Makefile")))
        q = _by_issue(fx.run())
        self.assertEqual(q[11]["base"], q[10]["branch"])
        self.assertIsNone(q[12]["order"])
        self.assertIn("depth", q[12]["reason"])

    def test_dependent_of_deferred_issue_is_deferred(self):
        fx = Fixture()
        fx.add(_issue(10, 30, body=_files_body("Makefile")))
        fx.add(_issue(11, 31, body=_files_body("Makefile")))
        fx.add(_issue(12, 32, body=_files_body("Makefile")))
        fx.add(_issue(13, 33, body="Depends on #12."))
        q = _by_issue(fx.run())
        self.assertIsNone(q[13]["order"])


class ParseTest(unittest.TestCase):
    def test_paths_from_body_skip_commands_and_placeholders(self):
        body = ("Run `make nightly-queue` and `gh api repos/{owner}/{repo}/pulls`. "
                "Edit `.ai/scripts/x.py`, `Makefile` and `docs/plans/PLAN-<ID>-01.md`.")
        self.assertEqual(nightly_queue.paths_in_body(body), {".ai/scripts/x.py", "Makefile"})

    def test_dependency_phrasings(self):
        self.assertEqual(nightly_queue.dependencies(f"Depends on: {P}-22. Spec: SPEC-{P}-NN slice S3. Refs #12."),
                         [f"{P}-22"])
        self.assertEqual(nightly_queue.dependencies(f"Depends on: #45 ({P}-29), #48 ({P}-30). Spec: S5."),
                         ["#45", f"{P}-29", "#48", f"{P}-30"])
        self.assertEqual(nightly_queue.dependencies("Run after #12 merges; see #99 later."), ["#12"])
        self.assertEqual(nightly_queue.dependencies("No links here, see #5."), [])

    def test_paths_only_from_scope_section(self):
        body = ("## Context to load\n- `AGENTS.md`\n- `.ai/templates/a.md`\n"
                "## Scope\n1. Edit `.ai/scripts/x.py` and `engine.py`.\n"
                "## Out of scope\n- `.ai/scripts/y.py`\n")
        self.assertEqual(nightly_queue.paths_in_body(body), {".ai/scripts/x.py"})



class TemplateUpdateTest(unittest.TestCase):
    def test_template_update_pull_request_without_issue_is_not_queued(self):
        fixture = Fixture()
        fixture.heads.add("template/update")
        fixture.pulls.append({"number": 950, "head": {"ref": "template/update"}, "base": {"ref": "master"},
                              "title": "chore(template): update to v0.3.0", "body": "Template release: v0.3.0"})
        fixture.add(_issue(5, 45))
        queue = fixture.run()
        self.assertEqual([entry["issue"] for entry in queue], [5])
        self.assertNotIn("template/update", [entry["branch"] for entry in queue])

if __name__ == "__main__":
    unittest.main()
