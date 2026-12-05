"""Tests for .ai/scripts/check-locks.py (stdlib unittest only)."""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "check-locks.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_locks", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check_locks = _load_module()


def _plan(status, items):
    lines = [
        "---",
        'plan_id: "PLAN-TEST-01"',
        f'status: "{status}" # pending | in_progress | completed',
        'agent_id: "test-agent"',
        "locked_files:",
    ]
    lines.extend(items)
    lines.extend(["---", "", "# Plan body", "- a list item: with a colon"])
    return "\n".join(lines) + "\n"


def _dict_item(path):
    return [
        f'  - path: "{path}"',
        '    mode: "exclusive" # exclusive | shared-read',
        '    acquired_at: "2026-12-03T00:00:00Z"',
    ]


class CheckLocksTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.plans = os.path.join(self.root, "docs", "plans")
        os.makedirs(self.plans)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, content):
        with open(os.path.join(self.plans, name), "w", encoding="utf-8") as f:
            f.write(content)

    def run_check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_locks.LockValidator.main(["--root", self.root])
        return code, json.loads(out.getvalue())

    def test_collision_exits_1(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("Makefile")))
        self.write("PLAN-B-01.md", _plan("in_progress", _dict_item("Makefile")))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(len(payload["violations"]), 1)
        self.assertEqual(payload["violations"][0]["file"], "Makefile")

    def test_completed_plan_ignored(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("Makefile")))
        self.write("PLAN-B-01.md", _plan("completed", _dict_item("Makefile")))
        code, payload = self.run_check()
        self.assertEqual(code, 0)
        self.assertEqual(payload["violations"], [])
        self.assertEqual(payload["metadata"]["active_locks"], ["Makefile"])

    def test_dict_and_string_items_collide(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("src/web/index.ts")))
        self.write("PLAN-B-01.md", _plan("in_progress", ['  - "src/web/index.ts"', "  - src/web/other.ts"]))
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["src/web/index.ts"])
        self.assertEqual(
            payload["metadata"]["active_locks"], ["src/web/index.ts", "src/web/other.ts"]
        )

    def test_malformed_frontmatter_is_violation(self):
        self.write("PLAN-A-01.md", "---\nstatus: \"in_progress\"\nlocked_files:\n  this is not a list item\n---\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(payload["violations"][0]["rule"], "Plan frontmatter must be parseable")

    def test_missing_frontmatter_is_violation(self):
        self.write("PLAN-A-01.md", "# No frontmatter here\n")
        code, payload = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(payload["violations"][0]["rule"], "Plan frontmatter must be parseable")

    def test_readme_is_not_a_plan(self):
        self.write("README.md", "# Plans\n\nThis folder holds plans.\n")
        code, _ = self.run_check()
        self.assertEqual(code, 0)


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


class RegistryCheckTest(unittest.TestCase):
    """check-locks reads the remote-ref registry of `origin`."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp = self._tmp.name
        self.tmp = tmp
        self.origin = os.path.join(tmp, "origin.git")
        _git(tmp, "init", "-q", "--bare", self.origin)
        self.root = os.path.join(tmp, "root")
        self.other = os.path.join(tmp, "other")
        _git(tmp, "clone", "-q", self.origin, self.root)
        _git(tmp, "clone", "-q", self.origin, self.other)
        self.plans = os.path.join(self.root, "docs", "plans")
        os.makedirs(self.plans)
        self.registry = check_locks.lock_registry

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, content):
        with open(os.path.join(self.plans, name), "w", encoding="utf-8") as f:
            f.write(content)

    def run_check(self, root=None, env=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, env or {}, clear=False):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = check_locks.LockValidator.main(["--root", root or self.root])
        return code, json.loads(out.getvalue()), err.getvalue()

    def test_registry_conflict_is_violation(self):
        self.registry.acquire(self.other, "PLAN-OTHER-01", ["packages/x/a.py"], branch="other")
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("./packages/x/a.py")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(len(payload["violations"]), 1)
        violation = payload["violations"][0]
        self.assertEqual(violation["file"], "./packages/x/a.py")
        self.assertEqual(violation["rule"], "Multi-Agent Concurrency Invariant")
        self.assertIn("PLAN-OTHER-01", violation["message"])
        self.assertIn("fix", violation)

    def test_own_registry_lock_is_not_a_conflict(self):
        self.registry.acquire(self.root, "PLAN-MINE-01", ["packages/x/a.py"])
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("packages/x/a.py")))
        code, payload, err = self.run_check()
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["metadata"]["warnings"], [])
        self.assertEqual(err, "")

    def test_drift_is_a_warning(self):
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("packages/x/a.py")))
        code, payload, err = self.run_check()
        self.assertEqual(code, 0)
        self.assertEqual(len(payload["metadata"]["warnings"]), 1)
        self.assertIn("drift", payload["metadata"]["warnings"][0])
        self.assertIn("make lock-acquire PLAN=PLAN-MINE-01", payload["metadata"]["warnings"][0])
        self.assertEqual(len(err.splitlines()), 1)

    def test_compared_plans_counts_local_and_registry_plans(self):
        self.registry.acquire(self.other, "PLAN-OTHER-01", ["packages/y/b.py"])
        self.registry.acquire(self.root, "PLAN-MINE-01", ["packages/x/a.py"])
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("packages/x/a.py")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 0)
        self.assertEqual(payload["metadata"]["compared_plans"], 2)
        self.assertEqual(payload["metadata"]["registry"], "ok")

    def test_no_origin_warns_once(self):
        _git(self.root, "remote", "remove", "origin")
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("packages/x/a.py")))
        code, payload, err = self.run_check()
        self.assertEqual(code, 0)
        self.assertEqual(payload["metadata"]["registry"], "skipped")
        self.assertEqual(len(payload["metadata"]["warnings"]), 1)
        self.assertEqual(len(err.splitlines()), 1)
        self.assertIn("warning", err)

    def test_unreachable_origin_warns_and_passes(self):
        """Review finding 1: offline commits must not be blocked; only lock-acquire fails closed."""
        _git(self.root, "remote", "set-url", "origin", os.path.join(self.tmp, "missing.git"))
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("packages/x/a.py")))
        code, payload, err = self.run_check()
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["violations"], [])
        self.assertEqual(payload["metadata"]["registry"], "unavailable")
        self.assertEqual(len(payload["metadata"]["warnings"]), 1)
        self.assertEqual(len(err.splitlines()), 1)

    def test_expired_registry_locks_do_not_fail(self):
        """PR 55 review F4: lock-acquire steals locks past lease + grace, so check-locks must not fail on them."""
        self.registry.acquire(self.other, "PLAN-OLD-01", ["packages/auth/", "packages/x/a.py"],
                              branch="old", now="2020-01-01T00:00:00Z")
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("packages/auth/src/x.py")
                                             + _dict_item("packages/x/a.py")))
        code, payload, err = self.run_check()
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["violations"], [])
        self.assertIn("expired", err)

    def push_raw_lock(self, ref, message):
        self._push_raw_lock(ref, message)

    def test_done_plan_does_not_hold_its_files(self):
        """PR 55 re-review R1: a squash-merged plan still in_progress on master, marked done, holds nothing."""
        self.write("PLAN-OLD-01.md", _plan("in_progress", _dict_item("packages/x/a.py")))
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("packages/x/a.py")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 1)  # without the marker it is a collision
        self.registry.mark_done(self.other, "PLAN-OLD-01")
        code, payload, err = self.run_check()
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["violations"], [])
        self.assertIn("PLAN-OLD-01", err)
        self.assertIn("done", err)

    def test_lease_time_reuses_the_clock_cache(self):
        """PR 55 re-review R6: no extra uncached ls-remote for the lease time."""
        self.registry.acquire(self.other, "PLAN-OTHER-01", ["packages/x/a.py"], branch="other")
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("packages/y/a.py")))
        self.registry.lease_now(self.root)  # fills .ai/cache/registry-clock.json
        real = self.registry.registry_now
        calls = []

        def counting(*args, **kwargs):
            calls.append(args)
            return real(*args, **kwargs)

        with mock.patch.object(self.registry, "registry_now", counting):
            code, payload, _ = self.run_check()
        self.assertEqual(code, 0, payload)
        self.assertEqual(calls, [])

    def _push_raw_lock(self, ref, message):
        tree = subprocess.run(
            ["git", "hash-object", "-t", "tree", "-w", "--stdin"], cwd=self.other, input="",
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@invalid",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@invalid")
        sha = subprocess.run(
            ["git", "commit-tree", tree, "-m", message], cwd=self.other, env=env,
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        _git(self.other, "push", "-q", "origin", f"{sha}:{ref}")

    def test_registry_lookup_uses_the_ref_name(self):
        """Review finding 5: a record whose 'key' disagrees with its ref still blocks that ref's path."""
        record = {"path": "packages/x/a.py", "key": "something/else", "plan": "PLAN-OTHER-01"}
        self.push_raw_lock("refs/ai-locks/packages__x__a.py", json.dumps(record))
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("packages/x/a.py")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("PLAN-OTHER-01", payload["violations"][0]["message"])

    def test_malformed_registry_record_is_violation(self):
        """Review finding 5: a lock commit without a JSON owner record is a violation that names the ref."""
        self.push_raw_lock("refs/ai-locks/packages__y__b.py", "not json")
        code, payload, _ = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(payload["violations"][0]["file"], "refs/ai-locks/packages__y__b.py")
        self.assertEqual(payload["violations"][0]["rule"], "Lock registry records must be valid")

    def test_local_plans_collide_on_normalized_path(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("./Makefile")))
        self.write("PLAN-B-01.md", _plan("in_progress", _dict_item("makefile")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(len(payload["violations"]), 1)

    def test_registry_directory_lock_conflicts(self):
        self.registry.acquire(self.other, "PLAN-OTHER-01", ["packages/auth/"], branch="other")
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("packages/auth/src/x.py")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("PLAN-OTHER-01", payload["violations"][0]["message"])

    def test_registry_same_domain_warns(self):
        self.registry.acquire(self.other, "PLAN-OTHER-01", ["packages/x/a.py"], branch="other")
        self.write("PLAN-MINE-01.md", _plan("in_progress", _dict_item("packages/x/b.py")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 0, payload)
        self.assertTrue(any("same domain" in w and "PLAN-OTHER-01" in w for w in payload["metadata"]["warnings"]))

    def test_invalid_path_in_active_plan_is_violation(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("../outside.py")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(payload["violations"][0]["rule"], "Lock paths must stay inside the repository")


class OverlapCheckTest(unittest.TestCase):
    """AIF-24: directory, domain and public-contract overlaps between local plans; shared-read warning."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.plans = os.path.join(self.root, "docs", "plans")
        os.makedirs(self.plans)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, content):
        with open(os.path.join(self.plans, name), "w", encoding="utf-8") as f:
            f.write(content)

    def run_check(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_locks.LockValidator.main(["--root", self.root])
        return code, json.loads(out.getvalue()), err.getvalue()

    def domain_warnings(self, payload):
        return [w for w in payload["metadata"]["warnings"] if "same domain" in w]

    def test_directory_covers_file(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("packages/auth/")))
        self.write("PLAN-B-01.md", _plan("in_progress", _dict_item("packages/auth/src/x.py")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual([v["file"] for v in payload["violations"]], ["packages/auth/src/x.py"])
        self.assertIn("PLAN-A-01", payload["violations"][0]["message"])

    def test_directory_matches_whole_segments(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("packages/auth/")))
        self.write("PLAN-B-01.md", _plan("in_progress", _dict_item("packages/auth-client/x.py")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 0, payload)
        self.assertEqual(self.domain_warnings(payload), [])

    def test_same_domain_warns_and_passes(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("packages/x/a.py")))
        self.write("PLAN-B-01.md", _plan("in_progress", _dict_item("packages/x/b.py")))
        code, payload, err = self.run_check()
        self.assertEqual(code, 0, payload)
        warnings = self.domain_warnings(payload)
        self.assertEqual(len(warnings), 1)
        self.assertIn("PLAN-A-01", warnings[0])
        self.assertIn("PLAN-B-01", warnings[0])
        self.assertIn("same domain", err)

    def test_public_contract_conflicts(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("packages/x/__init__.py")))
        self.write("PLAN-B-01.md", _plan("in_progress", _dict_item("packages/x/src/y.py")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(len(payload["violations"]), 1)

    def test_shared_read_warns(self):
        item = ['  - path: "packages/x/a.py"', '    mode: "shared-read"']
        self.write("PLAN-A-01.md", _plan("in_progress", item))
        code, payload, err = self.run_check()
        self.assertEqual(code, 0, payload)
        shared = [w for w in payload["metadata"]["warnings"] if "shared-read" in w]
        self.assertEqual(len(shared), 1)
        self.assertIn("packages/x/a.py", shared[0])
        self.assertIn("check-locks: warning:", err)

    def test_exclusive_mode_comment_does_not_warn(self):
        self.write("PLAN-A-01.md", _plan("in_progress", _dict_item("packages/x/a.py")))
        code, payload, _ = self.run_check()
        self.assertEqual(code, 0)
        self.assertEqual([w for w in payload["metadata"]["warnings"] if "shared-read" in w], [])


class DiffCheckTest(unittest.TestCase):
    """check-locks --diff BASE: branch-diff paths locked by another plan fail (SPEC-AIF-12 F6)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp = self._tmp.name
        self.origin = os.path.join(tmp, "origin.git")
        _git(tmp, "init", "-q", "--bare", "-b", "master", self.origin)
        self.root = os.path.join(tmp, "root")
        self.other = os.path.join(tmp, "other")
        _git(tmp, "clone", "-q", self.origin, self.root)
        _git(tmp, "clone", "-q", self.origin, self.other)
        for cwd in (self.root, self.other):
            _git(cwd, "config", "user.email", "t@example.com")
            _git(cwd, "config", "user.name", "t")
        self.write("packages/x/a.py", "a\n")
        self.write("packages/x/b.py", "b\n")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "init")
        _git(self.root, "push", "-q", "origin", "HEAD:master")
        _git(self.root, "fetch", "-q", "origin")
        _git(self.root, "switch", "-q", "-c", "work")
        self.registry = check_locks.lock_registry

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, content):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    def commit(self, rel, content):
        self.write(rel, content)
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", f"change {rel}")

    def run_diff(self, base="origin/master", env=None):
        out, err = io.StringIO(), io.StringIO()
        patched = {"AI_PLAN_ID": "", "CI": "", "GITHUB_ACTIONS": ""}
        patched.update(env or {})
        with mock.patch.dict(os.environ, patched, clear=False):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = check_locks.LockValidator.main(["--root", self.root, "--diff", base])
        return code, json.loads(out.getvalue()), err.getvalue()

    def test_diff_path_locked_by_other_plan_fails(self):
        self.registry.acquire(self.other, "PLAN-OTHER-01", ["packages/x/a.py"], branch="other")
        self.commit("packages/x/a.py", "changed\n")
        code, payload, _ = self.run_diff()
        self.assertEqual(code, 1, payload)
        self.assertEqual([v["file"] for v in payload["violations"]], ["packages/x/a.py"])
        self.assertIn("PLAN-OTHER-01", payload["violations"][0]["message"])
        self.assertEqual(payload["violations"][0]["rule"], "Multi-Agent Concurrency Invariant")

    def test_diff_without_locked_paths_passes(self):
        self.registry.acquire(self.other, "PLAN-OTHER-01", ["packages/x/a.py"], branch="other")
        self.commit("packages/x/b.py", "changed\n")
        code, payload, _ = self.run_diff()
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["metadata"]["diff_paths"], 1)

    def test_lock_of_a_plan_in_the_diff_is_own(self):
        self.registry.acquire(self.other, "PLAN-MINE-01", ["packages/x/a.py"], branch="work")
        self.commit("docs/plans/PLAN-MINE-01.md", _plan("completed", _dict_item("packages/x/a.py")))
        self.commit("packages/x/a.py", "changed\n")
        code, payload, _ = self.run_diff()
        self.assertEqual(code, 0, payload)

    def test_ai_plan_id_is_own(self):
        self.registry.acquire(self.other, "PLAN-MINE-01", ["packages/x/a.py"], branch="work")
        self.commit("packages/x/a.py", "changed\n")
        code, payload, _ = self.run_diff(env={"AI_PLAN_ID": "PLAN-MINE-01"})
        self.assertEqual(code, 0, payload)

    def test_deleted_path_is_checked(self):
        self.registry.acquire(self.other, "PLAN-OTHER-01", ["packages/x/a.py"], branch="other")
        _git(self.root, "rm", "-q", "packages/x/a.py")
        _git(self.root, "commit", "-q", "-m", "delete")
        code, payload, _ = self.run_diff()
        self.assertEqual(code, 1, payload)

    def test_unknown_base_is_a_violation(self):
        code, payload, _ = self.run_diff(base="origin/nope")
        self.assertEqual(code, 1)
        self.assertIn("origin/nope", payload["violations"][0]["message"])

    def test_unreachable_registry_fails_closed_in_ci(self):
        """PR 55 review F6: in CI the hard gate must not pass when it could not read the registry."""
        self.commit("packages/x/a.py", "changed\n")
        _git(self.root, "remote", "set-url", "origin", os.path.join(self._tmp.name, "missing.git"))
        code, payload, _ = self.run_diff(base="HEAD~1", env={"GITHUB_ACTIONS": "true"})
        self.assertEqual(code, 1, payload)
        self.assertIn("registry", payload["violations"][0]["message"])
        code, payload, err = self.run_diff(base="HEAD~1")
        self.assertEqual(code, 0, payload)
        self.assertIn("not checked", err)

    def test_no_origin_warns_and_passes(self):
        self.commit("packages/x/a.py", "changed\n")
        _git(self.root, "remote", "remove", "origin")
        code, payload, err = self.run_diff(base="HEAD~1")
        self.assertEqual(code, 0, payload)
        self.assertIn("origin", err)


if __name__ == "__main__":
    unittest.main()
