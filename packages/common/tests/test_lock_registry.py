"""Tests for .ai/scripts/lock_registry.py and the lock-acquire / lock-release CLIs.

Each test uses a bare repository as `origin` and temporary clones (stdlib unittest only).
"""

import importlib.util
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPTS = os.path.join(REPO_ROOT, ".ai", "scripts")
ACQUIRE = os.path.join(SCRIPTS, "lock-acquire.py")
RELEASE = os.path.join(SCRIPTS, "lock-release.py")


def _load_module():
    spec = importlib.util.spec_from_file_location("lock_registry", os.path.join(SCRIPTS, "lock_registry.py"))
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["lock_registry"] = module
    spec.loader.exec_module(module)
    return module


lock_registry = _load_module()


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def _plan_text(plan_id, paths):
    lines = ["---", f'plan_id: "{plan_id}"', 'status: "in_progress"', 'agent_id: "test-agent"', "locked_files:"]
    for path in paths:
        lines.extend([f'  - path: "{path}"', '    mode: "exclusive"'])
    lines.extend(["---", "", "# Plan"])
    return "\n".join(lines) + "\n"


class OriginTestCase(unittest.TestCase):
    """A bare origin and two clones, A and B."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.origin = os.path.join(self.tmp, "origin.git")
        _git(self.tmp, "init", "-q", "--bare", self.origin)
        self.a = self.clone("a")
        self.b = self.clone("b")

    def tearDown(self):
        self._tmp.cleanup()

    def clone(self, name):
        path = os.path.join(self.tmp, name)
        _git(self.tmp, "clone", "-q", self.origin, path)
        return path

    def remote_refs(self):
        out = subprocess.run(
            ["git", "for-each-ref", "--format=%(refname)", "refs/ai-locks/"],
            cwd=self.origin, check=True, capture_output=True, text=True,
        ).stdout
        return sorted(line for line in out.splitlines() if line)

    def plans_holding(self):
        registry = lock_registry.read_registry(self.a)
        return sorted({entry.record.plan for entry in registry.values()})


class NormalizeTest(unittest.TestCase):
    def test_equivalent_spellings_have_one_key(self):
        spellings = [
            "packages/x/a.py",
            "./packages/x/a.py",
            "packages/x//a.py",
            "packages/y/../x/a.py",
            "Packages/X/a.py",
            " packages\\x\\a.py ",
            "packages/x/a.py/",
        ]
        keys = {lock_registry.lock_key(path) for path in spellings}
        self.assertEqual(keys, {"packages/x/a.py"})

    def test_normalize_keeps_case(self):
        self.assertEqual(lock_registry.normalize_lock_path("./Packages/X/a.py"), "Packages/X/a.py")

    def test_rejects_paths_outside_the_repo(self):
        for bad in [
            "/etc/passwd", "C:/x/a.py", "../a.py", "packages/../../a.py", ".git/config", ".", "", "  ",
            # Review finding 6: a .git segment anywhere, in any case.
            "packages/x/.git/config", "apps/web/.GIT/HEAD", "vendor/.git",
        ]:
            with self.subTest(path=bad):
                with self.assertRaises(lock_registry.LockPathError):
                    lock_registry.normalize_lock_path(bad)

    def test_ref_names_are_valid_and_distinct(self):
        paths = [
            "packages/x/a.py",
            ".github/workflows/ci.yml",
            "docs/a..b.md",
            "apps/web/x.lock",
            "apps/web/my file[1].ts",
            "packages/" + "d" * 300 + "/a.py",
        ]
        refs = [lock_registry.ref_for_key(lock_registry.lock_key(path)) for path in paths]
        self.assertEqual(len(set(refs)), len(refs))
        for ref in refs:
            with self.subTest(ref=ref):
                self.assertTrue(ref.startswith("refs/ai-locks/"))
                self.assertNotIn("/", ref[len("refs/ai-locks/"):])
                result = subprocess.run(["git", "check-ref-format", ref], capture_output=True)
                self.assertEqual(result.returncode, 0, ref)
        self.assertEqual(refs[0], "refs/ai-locks/packages__x__a.py")
        self.assertLessEqual(len(refs[-1]), len("refs/ai-locks/") + 200)


class RegistryTest(OriginTestCase):
    def test_acquire_creates_one_ref_per_path_with_owner_record(self):
        result = lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py", "Makefile"], agent="agent-a", branch="a")
        self.assertEqual(result.added, ["Makefile", "packages/x/a.py"])
        self.assertEqual(self.remote_refs(), ["refs/ai-locks/makefile", "refs/ai-locks/packages__x__a.py"])
        entry = lock_registry.read_registry(self.b)["refs/ai-locks/packages__x__a.py"]
        self.assertEqual(entry.record.plan, "PLAN-A")
        self.assertEqual(entry.record.path, "packages/x/a.py")
        self.assertEqual(entry.record.agent, "agent-a")
        self.assertEqual(entry.record.branch, "a")
        self.assertTrue(entry.record.lease_until > entry.record.acquired_at)

    def test_lease_is_four_hours(self):
        lock_registry.acquire(self.a, "PLAN-A", ["Makefile"], now="2026-12-04T10:00:00Z")
        record = lock_registry.read_registry(self.a)["refs/ai-locks/makefile"].record
        self.assertEqual(record.acquired_at, "2026-12-04T10:00:00Z")
        self.assertEqual(record.lease_until, "2026-12-04T14:00:00Z")

    def test_second_clone_is_refused(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        with self.assertRaises(lock_registry.LockConflict) as ctx:
            lock_registry.acquire(self.b, "PLAN-B", ["packages/x/a.py"])
        self.assertEqual(ctx.exception.holder.plan, "PLAN-A")
        self.assertEqual(self.plans_holding(), ["PLAN-A"])

    def test_other_spellings_are_refused(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        for spelling in ["./packages/x/a.py", "packages/x//a.py", "packages/y/../x/a.py", "Packages/X/a.py"]:
            with self.subTest(spelling=spelling):
                with self.assertRaises(lock_registry.LockConflict):
                    lock_registry.acquire(self.b, "PLAN-B", [spelling])
        self.assertEqual(self.plans_holding(), ["PLAN-A"])

    def test_concurrent_acquires_one_wins(self):
        for round_number in range(5):
            path = f"packages/race/file{round_number}.py"
            barrier = threading.Barrier(2)
            outcomes = {}

            def attempt(repo, plan):
                barrier.wait()
                try:
                    lock_registry.acquire(repo, plan, [path])
                    outcomes[plan] = "won"
                except lock_registry.LockConflict:
                    outcomes[plan] = "refused"

            threads = [
                threading.Thread(target=attempt, args=(self.a, "PLAN-A")),
                threading.Thread(target=attempt, args=(self.b, "PLAN-B")),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=60)
            with self.subTest(round=round_number):
                self.assertEqual(sorted(outcomes.values()), ["refused", "won"])

    def test_partial_failure_rolls_back(self):
        lock_registry.acquire(self.b, "PLAN-B", ["packages/x/b.py"])
        with self.assertRaises(lock_registry.LockConflict):
            lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py", "packages/x/b.py", "packages/x/c.py"])
        self.assertEqual(self.plans_holding(), ["PLAN-B"])
        self.assertEqual(self.remote_refs(), ["refs/ai-locks/packages__x__b.py"])

    def test_race_lost_mid_push_leaves_no_ref(self):
        """B locks b.py after A read the registry: A's push must change nothing."""
        lock_registry.acquire(self.b, "PLAN-B", ["packages/x/b.py"])
        real_read = lock_registry.read_registry
        calls = []

        def stale_then_real(repo, remote="origin"):
            calls.append(repo)
            return {} if len(calls) == 1 else real_read(repo, remote)

        with mock.patch.object(lock_registry, "read_registry", stale_then_real):
            with self.assertRaises(lock_registry.LockConflict) as ctx:
                lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py", "packages/x/b.py", "packages/x/c.py"])
        self.assertEqual(ctx.exception.holder.plan, "PLAN-B")
        self.assertEqual(self.remote_refs(), ["refs/ai-locks/packages__x__b.py"])

    def test_reacquire_renews_and_adds(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"], now="2026-12-04T10:00:00Z")
        result = lock_registry.acquire(
            self.a, "PLAN-A", ["packages/x/a.py", "packages/x/b.py"], now="2026-12-04T11:00:00Z"
        )
        self.assertEqual(result.added, ["packages/x/b.py"])
        self.assertEqual(result.renewed, ["packages/x/a.py"])
        record = lock_registry.read_registry(self.a)["refs/ai-locks/packages__x__a.py"].record
        self.assertEqual(record.lease_until, "2026-12-04T15:00:00Z")

    def test_release_deletes_only_own_refs(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py", "Makefile"])
        lock_registry.acquire(self.b, "PLAN-B", ["packages/x/b.py"])
        released = lock_registry.release(self.a, "PLAN-A")
        self.assertEqual(released, ["Makefile", "packages/x/a.py"])
        self.assertEqual(self.remote_refs(), ["refs/ai-locks/packages__x__b.py"])

    def test_unreachable_origin_raises(self):
        _git(self.a, "remote", "set-url", "origin", os.path.join(self.tmp, "missing.git"))
        with self.assertRaises(lock_registry.RegistryUnavailable):
            lock_registry.acquire(self.a, "PLAN-A", ["Makefile"])

    def local_refs(self, repo):
        return subprocess.run(
            ["git", "for-each-ref", "--format=%(refname)"], cwd=repo, check=True, capture_output=True, text=True
        ).stdout

    def test_read_writes_no_local_ref(self):
        """Review finding 2: a read must not write refs that worktrees of one clone share."""
        lock_registry.acquire(self.b, "PLAN-B", ["packages/x/b.py"])
        before = self.local_refs(self.a)
        entries = lock_registry.read_registry(self.a)
        self.assertEqual(sorted(entries), ["refs/ai-locks/packages__x__b.py"])
        self.assertEqual(entries["refs/ai-locks/packages__x__b.py"].record.plan, "PLAN-B")
        self.assertEqual(self.local_refs(self.a), before)

    def test_concurrent_reads_in_one_clone_succeed(self):
        """Review finding 2: parallel checks in one clone (two worktrees) never see origin as down."""
        lock_registry.acquire(self.b, "PLAN-B", ["packages/x/b.py", "packages/x/c.py"])
        errors = []

        def read():
            try:
                lock_registry.read_registry(self.a)
            except Exception as exc:  # noqa: BLE001 - the test records any failure
                errors.append(repr(exc))

        for _ in range(3):
            threads = [threading.Thread(target=read) for _ in range(8)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=60)
        self.assertEqual(errors, [])

    def test_push_timeout_after_server_applied_reports_acquired(self):
        """Review finding 3: the push reached origin, then the client timed out."""
        real_push = lock_registry._atomic_push

        def applied_then_timeout(repo, remote, updates):
            real_push(repo, remote, updates)
            raise lock_registry.RegistryTimeout("git push timed out after 10 s")

        with mock.patch.object(lock_registry, "_atomic_push", applied_then_timeout):
            result = lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py", "Makefile"])
        self.assertEqual(result.added, ["Makefile", "packages/x/a.py"])
        self.assertEqual(self.plans_holding(), ["PLAN-A"])

    def test_push_timeout_before_server_applied_says_not_applied(self):
        def timeout_only(repo, remote, updates):
            raise lock_registry.RegistryTimeout("git push timed out after 10 s")

        with mock.patch.object(lock_registry, "_atomic_push", timeout_only):
            with self.assertRaises(lock_registry.RegistryUnavailable) as ctx:
                lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        self.assertIn("not applied", str(ctx.exception))
        self.assertEqual(self.remote_refs(), [])

    def test_release_timeout_after_server_applied_reports_released(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        real_push = lock_registry._atomic_push

        def applied_then_timeout(repo, remote, updates):
            real_push(repo, remote, updates)
            raise lock_registry.RegistryTimeout("git push timed out after 10 s")

        with mock.patch.object(lock_registry, "_atomic_push", applied_then_timeout):
            self.assertEqual(lock_registry.release(self.a, "PLAN-A"), ["packages/x/a.py"])
        self.assertEqual(self.remote_refs(), [])

    def deny_lock_pushes(self):
        hook = os.path.join(self.origin, "hooks", "pre-receive")
        with open(hook, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\necho 'refs/ai-locks is protected by policy' >&2\nexit 1\n")
        os.chmod(hook, 0o755)

    def test_server_rejection_is_not_reported_as_unreachable(self):
        """Review finding 4: a server rule that rejects the push names the real reason."""
        self.deny_lock_pushes()
        with self.assertRaises(lock_registry.PushRejected) as ctx:
            lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        self.assertNotIsInstance(ctx.exception, lock_registry.RegistryUnavailable)
        self.assertIn("pre-receive hook declined", str(ctx.exception))

    def test_invalid_path_acquires_nothing(self):
        with self.assertRaises(lock_registry.LockPathError):
            lock_registry.acquire(self.a, "PLAN-A", ["Makefile", "../outside.py"])
        self.assertEqual(self.remote_refs(), [])


class CliTest(OriginTestCase):
    def write_plan(self, repo, plan_id, paths):
        plans = os.path.join(repo, "docs", "plans")
        os.makedirs(plans, exist_ok=True)
        with open(os.path.join(plans, f"{plan_id}.md"), "w", encoding="utf-8") as f:
            f.write(_plan_text(plan_id, paths))

    def run_cli(self, script, repo, plan_id):
        return subprocess.run(
            [sys.executable, script, plan_id], cwd=repo, capture_output=True, text=True, timeout=120
        )

    def test_second_clone_is_refused_and_names_holder(self):
        self.write_plan(self.a, "PLAN-A-01", ["packages/x/a.py"])
        self.write_plan(self.b, "PLAN-B-01", ["packages/x/a.py"])
        first = self.run_cli(ACQUIRE, self.a, "PLAN-A-01")
        self.assertEqual(first.returncode, 0, first.stderr)
        second = self.run_cli(ACQUIRE, self.b, "PLAN-B-01")
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("PLAN-A-01", second.stdout + second.stderr)

    def test_reacquire_adds_only_new_path(self):
        self.write_plan(self.a, "PLAN-A-01", ["packages/x/a.py"])
        self.assertEqual(self.run_cli(ACQUIRE, self.a, "PLAN-A-01").returncode, 0)
        self.write_plan(self.a, "PLAN-A-01", ["packages/x/a.py", "packages/x/b.py"])
        again = self.run_cli(ACQUIRE, self.a, "PLAN-A-01")
        self.assertEqual(again.returncode, 0, again.stderr)
        added = [line for line in again.stdout.splitlines() if line.startswith("added: ")]
        self.assertEqual(added, ["added: packages/x/b.py"])
        self.assertNotIn("added: packages/x/a.py", again.stdout)
        self.assertEqual(
            self.remote_refs(), ["refs/ai-locks/packages__x__a.py", "refs/ai-locks/packages__x__b.py"]
        )

    def test_unreachable_origin_fails_closed(self):
        self.write_plan(self.a, "PLAN-A-01", ["packages/x/a.py"])
        _git(self.a, "remote", "set-url", "origin", os.path.join(self.tmp, "missing.git"))
        result = self.run_cli(ACQUIRE, self.a, "PLAN-A-01")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unreachable", result.stderr)
        self.assertIn("no lock was changed", result.stderr)

    def test_server_rejection_message_names_the_reason(self):
        self.write_plan(self.a, "PLAN-A-01", ["packages/x/a.py"])
        hook = os.path.join(self.origin, "hooks", "pre-receive")
        with open(hook, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\nexit 1\n")
        os.chmod(hook, 0o755)
        result = self.run_cli(ACQUIRE, self.a, "PLAN-A-01")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("rejected", result.stderr)
        self.assertNotIn("unreachable", result.stderr)

    def test_missing_plan_is_an_error(self):
        result = self.run_cli(ACQUIRE, self.a, "PLAN-NOPE-01")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.remote_refs(), [])

    def test_release_removes_plan_locks(self):
        self.write_plan(self.a, "PLAN-A-01", ["packages/x/a.py"])
        self.assertEqual(self.run_cli(ACQUIRE, self.a, "PLAN-A-01").returncode, 0)
        result = self.run_cli(RELEASE, self.a, "PLAN-A-01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("released: packages/x/a.py", result.stdout)
        self.assertEqual(self.remote_refs(), [])


if __name__ == "__main__":
    unittest.main()
