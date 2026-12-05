"""Tests for .ai/scripts/lock_registry.py and the lock-acquire / lock-release CLIs.

Each test uses a bare repository as `origin` and temporary clones (stdlib unittest only).
"""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPTS = os.path.join(REPO_ROOT, ".ai", "scripts")
ACQUIRE = os.path.join(SCRIPTS, "lock-acquire.py")
RELEASE = os.path.join(SCRIPTS, "lock-release.py")
REGISTRY = os.path.join(SCRIPTS, "lock_registry.py")
LOCKS = os.path.join(SCRIPTS, "locks.py")
UNLOCK = os.path.join(SCRIPTS, "unlock.py")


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


def at(text):
    """A fixed clock for the registry: returns the UTC time `text` (YYYY-MM-DDTHH:MM:SSZ)."""
    moment = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return lambda: moment


class LeaseTest(OriginTestCase):
    """AIF-22: lease, heartbeat and steal, with an injected clock."""

    START = "2026-12-04T10:00:00Z"  # lease_until is 14:00:00Z

    def lease_of(self, repo, ref="refs/ai-locks/packages__x__a.py"):
        return lock_registry.read_registry(repo)[ref].record

    def test_clock_sets_acquired_at_and_lease(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"], clock=at(self.START))
        record = self.lease_of(self.a)
        self.assertEqual(record.acquired_at, "2026-12-04T10:00:00Z")
        self.assertEqual(record.lease_until, "2026-12-04T14:00:00Z")

    def test_steal_after_grace_succeeds(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"], agent="agent-a", clock=at(self.START))
        result = lock_registry.acquire(self.b, "PLAN-B", ["packages/x/a.py"], clock=at("2026-12-04T14:11:00Z"))
        self.assertEqual(result.stolen, ["packages/x/a.py"])
        self.assertEqual(result.added, [])
        record = self.lease_of(self.b)
        self.assertEqual(record.plan, "PLAN-B")
        self.assertEqual(record.lease_until, "2026-12-04T18:11:00Z")
        self.assertIn("PLAN-A", record.previous_owner)
        self.assertIn("agent-a", record.previous_owner)

    def test_steal_before_lease_end_refused(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"], clock=at(self.START))
        with self.assertRaises(lock_registry.LockConflict):
            lock_registry.acquire(self.b, "PLAN-B", ["packages/x/a.py"], clock=at("2026-12-04T13:59:00Z"))
        self.assertEqual(self.plans_holding(), ["PLAN-A"])

    def test_steal_inside_grace_refused(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"], clock=at(self.START))
        with self.assertRaises(lock_registry.LockConflict):
            lock_registry.acquire(self.b, "PLAN-B", ["packages/x/a.py"], clock=at("2026-12-04T14:09:00Z"))
        self.assertEqual(self.plans_holding(), ["PLAN-A"])

    def test_steal_loses_cas_to_heartbeat(self):
        """The thief read an expired record, then the owner renewed: the steal must change nothing."""
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"], clock=at(self.START))
        stale = lock_registry.read_registry(self.b)
        lock_registry.heartbeat(self.a, "PLAN-A", clock=at("2026-12-04T14:20:00Z"))
        real_read = lock_registry.read_registry
        calls = []

        def stale_then_real(repo, remote="origin"):
            calls.append(repo)
            return stale if len(calls) == 1 else real_read(repo, remote)

        with mock.patch.object(lock_registry, "read_registry", stale_then_real):
            with self.assertRaises(lock_registry.LockConflict):
                lock_registry.acquire(self.b, "PLAN-B", ["packages/x/a.py"], clock=at("2026-12-04T14:21:00Z"))
        record = self.lease_of(self.a)
        self.assertEqual(record.plan, "PLAN-A")
        self.assertEqual(record.lease_until, "2026-12-04T18:20:00Z")

    def test_heartbeat_renews_every_path_of_plan(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py", "Makefile"], clock=at(self.START))
        lock_registry.acquire(self.b, "PLAN-B", ["packages/x/b.py"], clock=at(self.START))
        renewed = lock_registry.heartbeat(self.a, "PLAN-A", clock=at("2026-12-04T12:30:00Z"))
        self.assertEqual(renewed, ["Makefile", "packages/x/a.py"])
        registry = lock_registry.read_registry(self.a)
        for ref in ["refs/ai-locks/makefile", "refs/ai-locks/packages__x__a.py"]:
            with self.subTest(ref=ref):
                self.assertEqual(registry[ref].record.lease_until, "2026-12-04T16:30:00Z")
                self.assertEqual(registry[ref].record.acquired_at, "2026-12-04T10:00:00Z")
                self.assertEqual(registry[ref].record.renewed_at, "2026-12-04T12:30:00Z")
        self.assertEqual(registry["refs/ai-locks/packages__x__b.py"].record.lease_until, "2026-12-04T14:00:00Z")

    def test_heartbeat_of_plan_without_locks_raises(self):
        with self.assertRaises(lock_registry.NoLocksHeld):
            lock_registry.heartbeat(self.a, "PLAN-A", clock=at(self.START))


class StateTest(unittest.TestCase):
    def test_plan_id_file_wins_over_environment(self):
        """PR 55 re-review R4: the edited worktree's plan id beats the session's AI_PLAN_ID."""
        with tempfile.TemporaryDirectory() as root:
            with mock.patch.dict(os.environ, {"AI_PLAN_ID": "PLAN-SESSION-01"}):
                self.assertEqual(lock_registry.current_plan(root), "PLAN-SESSION-01")
                os.makedirs(os.path.join(root, ".ai", "cache"))
                with open(os.path.join(root, ".ai", "cache", "plan-id"), "w", encoding="utf-8") as f:
                    f.write("PLAN-WORKTREE-01\n")
                self.assertEqual(lock_registry.current_plan(root), "PLAN-WORKTREE-01")

    """AIF-22: `make locks` states live | expiring | expired | orphan."""

    def record(self, lease_until="2026-12-04T14:00:00Z"):
        return lock_registry.LockRecord(
            path="a", key="a", plan="PLAN-A", acquired_at="2026-12-04T10:00:00Z", lease_until=lease_until
        )

    def state(self, now, known=True, record=None):
        moment = at(now)()
        return lock_registry.lock_state(record or self.record(), moment, plan_known=known)

    def test_states(self):
        self.assertEqual(self.state("2026-12-04T11:00:00Z"), "live")
        self.assertEqual(self.state("2026-12-04T13:45:00Z"), "expiring")
        self.assertEqual(self.state("2026-12-04T14:00:01Z"), "expired")
        self.assertEqual(self.state("2026-12-04T11:00:00Z", known=False), "orphan")

    def test_unreadable_lease_is_expired(self):
        self.assertEqual(self.state("2026-12-04T11:00:00Z", record=self.record(lease_until="")), "expired")


class RegistryTimeTest(unittest.TestCase):
    """AIF-22 / F8: the lease is compared with the registry's time, not the local clock."""

    TRACE = (
        "18:00:00.000000 http.c:756  <= Recv header, 0000000017 bytes (0x00000011)\n"
        "18:00:00.000000 http.c:768  <= Recv header: HTTP/2 200\n"
        "18:00:00.000000 http.c:768  <= Recv header: date: Fri, 04 Dec 2026 18:00:05 GMT\n"
    )

    def test_parses_server_date_header(self):
        self.assertEqual(
            lock_registry.parse_server_date(self.TRACE),
            datetime(2026, 12, 4, 18, 0, 5, tzinfo=timezone.utc),
        )

    def test_no_date_header_gives_none(self):
        self.assertIsNone(lock_registry.parse_server_date("no headers here\n"))

    def test_registry_now_falls_back_to_local_for_file_remote(self):
        with tempfile.TemporaryDirectory() as tmp:
            origin = os.path.join(tmp, "origin.git")
            _git(tmp, "init", "-q", "--bare", origin)
            clone = os.path.join(tmp, "a")
            _git(tmp, "clone", "-q", origin, clone)
            clock = lock_registry.registry_now(clone, local=at("2026-12-04T10:00:00Z"))
        self.assertEqual(clock.source, "local")
        self.assertEqual(clock.now, at("2026-12-04T10:00:00Z")())

    def test_registry_now_uses_server_date_and_reports_skew(self):
        trace = mock.Mock(returncode=0, stdout="", stderr=self.TRACE)
        with mock.patch.object(lock_registry, "_git", return_value=trace):
            clock = lock_registry.registry_now("/nowhere", local=at("2026-12-04T17:40:00Z"))
        self.assertEqual(clock.source, "server")
        self.assertEqual(clock.now, datetime(2026, 12, 4, 18, 0, 5, tzinfo=timezone.utc))
        self.assertEqual(clock.skew, timedelta(minutes=20, seconds=5))
        self.assertTrue(clock.skew_warning())


class LeaseCliTest(OriginTestCase):
    """AIF-22: make agent-heartbeat, make locks and make unlock as commands."""

    def write_plan(self, repo, plan_id, paths):
        plans = os.path.join(repo, "docs", "plans")
        os.makedirs(plans, exist_ok=True)
        with open(os.path.join(plans, f"{plan_id}.md"), "w", encoding="utf-8") as f:
            f.write(_plan_text(plan_id, paths))

    def run_script(self, args, repo, stdin=""):
        return subprocess.run(
            [sys.executable, *args], cwd=repo, capture_output=True, text=True, timeout=120, input=stdin
        )

    def test_heartbeat_cli_renews(self):
        lock_registry.acquire(self.a, "PLAN-A-01", ["packages/x/a.py"], clock=at("2026-12-04T10:00:00Z"))
        result = self.run_script([REGISTRY, "heartbeat", "PLAN-A-01"], self.a)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("renewed: packages/x/a.py", result.stdout)
        record = lock_registry.read_registry(self.a)["refs/ai-locks/packages__x__a.py"].record
        self.assertGreater(record.lease_until, "2026-12-04T14:00:00Z")

    def test_heartbeat_cli_without_locks_fails_unless_soft(self):
        hard = self.run_script([REGISTRY, "heartbeat", "PLAN-A-01"], self.a)
        self.assertNotEqual(hard.returncode, 0)
        soft = self.run_script([REGISTRY, "heartbeat", "--soft", "PLAN-A-01"], self.a)
        self.assertEqual(soft.returncode, 0, soft.stderr)
        self.assertIn("warning", soft.stderr)

    def test_soft_heartbeat_unreachable_exits_zero(self):
        _git(self.a, "remote", "set-url", "origin", os.path.join(self.tmp, "missing.git"))
        soft = self.run_script([REGISTRY, "heartbeat", "--soft", "PLAN-A-01"], self.a)
        self.assertEqual(soft.returncode, 0, soft.stderr)
        self.assertIn("warning", soft.stderr)

    def test_locks_one_live_row(self):
        self.write_plan(self.a, "PLAN-A-01", ["packages/x/a.py"])
        lock_registry.acquire(self.a, "PLAN-A-01", ["packages/x/a.py"], agent="agent-a")
        result = self.run_script([LOCKS], self.a)
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = [line for line in result.stdout.splitlines() if "packages/x/a.py" in line]
        self.assertEqual(len(rows), 1, result.stdout)
        self.assertIn("PLAN-A-01", rows[0])
        self.assertIn("agent-a", rows[0])
        self.assertTrue(rows[0].rstrip().endswith("live"), rows[0])
        header = result.stdout.splitlines()[0].split()
        self.assertEqual(header, ["PATH", "PLAN", "AGENT", "HOST", "AGE", "LEFT", "STATE"])

    def test_locks_marks_orphan_and_expired(self):
        lock_registry.acquire(self.a, "PLAN-GONE-01", ["packages/x/a.py"])
        self.write_plan(self.a, "PLAN-OLD-01", ["packages/x/b.py"])
        lock_registry.acquire(self.a, "PLAN-OLD-01", ["packages/x/b.py"], clock=at("2020-01-01T00:00:00Z"))
        result = self.run_script([LOCKS], self.a)
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = {line.split()[0]: line.split()[-1] for line in result.stdout.splitlines()[1:] if line.strip()}
        self.assertEqual(rows, {"packages/x/a.py": "orphan", "packages/x/b.py": "expired"})

    def test_locks_with_empty_registry(self):
        result = self.run_script([LOCKS], self.a)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("no locks", result.stdout)

    def test_unlock_live_without_force_refused(self):
        lock_registry.acquire(self.a, "PLAN-A-01", ["packages/x/a.py"], agent="agent-a")
        result = self.run_script([UNLOCK, "PLAN-A-01"], self.b)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PLAN-A-01", result.stdout + result.stderr)
        self.assertIn("FORCE=1", result.stderr)
        self.assertEqual(self.plans_holding(), ["PLAN-A-01"])

    def test_unlock_force_with_wrong_confirmation_refused(self):
        lock_registry.acquire(self.a, "PLAN-A-01", ["packages/x/a.py"])
        result = self.run_script([UNLOCK, "PLAN-A-01", "--force"], self.b, stdin="yes\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.plans_holding(), ["PLAN-A-01"])

    def test_unlock_force_with_confirmation_deletes(self):
        lock_registry.acquire(self.a, "PLAN-A-01", ["packages/x/a.py", "Makefile"])
        lock_registry.acquire(self.a, "PLAN-B-01", ["packages/x/b.py"])
        result = self.run_script([UNLOCK, "PLAN-A-01", "--force"], self.b, stdin="PLAN-A-01\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.remote_refs(), ["refs/ai-locks/packages__x__b.py"])
        self.assertIn("status: failed", result.stdout)

    def test_unlock_expired_without_force_deletes(self):
        lock_registry.acquire(self.a, "PLAN-A-01", ["packages/x/a.py"], clock=at("2020-01-01T00:00:00Z"))
        result = self.run_script([UNLOCK, "PLAN-A-01"], self.b)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.remote_refs(), [])

    def test_unlock_unknown_plan(self):
        result = self.run_script([UNLOCK, "PLAN-NONE-01"], self.b)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("holds no lock", result.stdout)


class OverlapTest(OriginTestCase):
    """AIF-24: directory locks, domain warnings and public-contract conflicts (SPEC-AIF-12 section 3)."""

    T = "2026-12-04T10:00:00Z"

    def acquire(self, repo, plan, paths):
        return lock_registry.acquire(repo, plan, paths, clock=at(self.T))

    def test_directory_lock_blocks_file_below(self):
        self.acquire(self.a, "PLAN-A-01", ["packages/auth/"])
        with self.assertRaises(lock_registry.LockConflict) as caught:
            self.acquire(self.b, "PLAN-B-01", ["packages/auth/src/x.py"])
        self.assertEqual(caught.exception.holder.plan, "PLAN-A-01")
        self.assertEqual(self.plans_holding(), ["PLAN-A-01"])

    def test_file_lock_blocks_directory_above(self):
        self.acquire(self.a, "PLAN-A-01", ["packages/auth/src/x.py"])
        with self.assertRaises(lock_registry.LockConflict):
            self.acquire(self.b, "PLAN-B-01", ["Packages/Auth/"])

    def test_directory_lock_matches_whole_segments(self):
        self.acquire(self.a, "PLAN-A-01", ["packages/auth/"])
        result = self.acquire(self.b, "PLAN-B-01", ["packages/auth-client/x.py"])
        self.assertEqual(result.added, ["packages/auth-client/x.py"])
        self.assertEqual(result.warnings, [])

    def test_directory_flag_is_stored_in_owner_record(self):
        self.acquire(self.a, "PLAN-A-01", ["packages/auth/", "packages/auth2/a.py"])
        records = {e.record.path: e.record for e in lock_registry.read_registry(self.a).values()}
        self.assertEqual(records["packages/auth"].directory, "true")
        self.assertEqual(records["packages/auth2/a.py"].directory, "")

    def test_same_domain_is_a_warning(self):
        self.acquire(self.a, "PLAN-A-01", ["packages/x/a.py"])
        result = self.acquire(self.b, "PLAN-B-01", ["packages/x/b.py"])
        self.assertEqual(result.added, ["packages/x/b.py"])
        self.assertEqual(len(result.warnings), 1)
        self.assertIn("PLAN-A-01", result.warnings[0])
        self.assertIn("packages/x", result.warnings[0])

    def test_public_contract_blocks_domain(self):
        self.acquire(self.a, "PLAN-A-01", ["packages/x/__init__.py"])
        with self.assertRaises(lock_registry.LockConflict):
            self.acquire(self.b, "PLAN-B-01", ["packages/x/src/y.py"])

    def test_public_contract_blocks_domain_either_order(self):
        self.acquire(self.a, "PLAN-A-01", ["apps/web/src/page.ts"])
        with self.assertRaises(lock_registry.LockConflict):
            self.acquire(self.b, "PLAN-B-01", ["apps/web/index.ts"])

    def test_nested_contract_name_is_not_a_contract(self):
        self.acquire(self.a, "PLAN-A-01", ["packages/x/src/__init__.py"])
        result = self.acquire(self.b, "PLAN-B-01", ["packages/x/src/y.py"])
        self.assertEqual(len(result.warnings), 1)

    def test_python_package_init_is_a_contract(self):
        """PR 55 review F2: context_router/__init__.py and agent_evals/__init__.py are contracts."""
        is_contract = lock_registry.is_contract
        self.assertTrue(is_contract("packages/context-router/context_router/__init__.py"))
        self.assertTrue(is_contract("packages/agent-evals/agent_evals/__init__.py"))
        self.assertTrue(is_contract("packages/x/src/x/__init__.py"))
        self.assertTrue(is_contract("packages/x/__init__.py"))
        self.assertFalse(is_contract("packages/x/src/__init__.py"))
        self.assertFalse(is_contract("packages/x/tests/__init__.py"))
        self.assertFalse(is_contract("packages/context-router/context_router/engine/__init__.py"))
        # PR 55 re-review R7: TypeScript and Go contracts under src/.
        self.assertTrue(is_contract("packages/web-sdk/src/index.ts"))
        self.assertTrue(is_contract("packages/x/src/api.go"))
        self.assertFalse(is_contract("packages/x/src/client.ts"))
        self.acquire(self.a, "PLAN-A-01", ["packages/context-router/context_router/__init__.py"])
        with self.assertRaises(lock_registry.LockConflict):
            self.acquire(self.b, "PLAN-B-01", ["packages/context-router/context_router/engine.py"])

    def test_expired_overlap_does_not_block(self):
        self.acquire(self.a, "PLAN-A-01", ["packages/auth/"])
        later = "2026-12-04T15:00:00Z"  # lease ended 14:00, grace 10 min
        result = lock_registry.acquire(self.b, "PLAN-B-01", ["packages/auth/src/x.py"], clock=at(later))
        self.assertEqual(result.added, ["packages/auth/src/x.py"])

    def test_overlap_levels(self):
        overlap = lock_registry.overlap
        self.assertEqual(overlap("packages/auth", True, "packages/auth/src/x.py", False), "conflict")
        self.assertEqual(overlap("packages/auth/src/x.py", False, "packages/auth", True), "conflict")
        self.assertEqual(overlap("packages/auth", True, "packages/auth-client/x.py", False), "")
        self.assertEqual(overlap("packages/x/a.py", False, "packages/x/b.py", False), "warning")
        self.assertEqual(overlap("packages/x/api.go", False, "packages/x/b.go", False), "conflict")
        self.assertEqual(overlap("docs/a.md", False, "docs/b.md", False), "")
        self.assertEqual(overlap("makefile", False, "makefile", False), "conflict")


class ConflictsForTest(OriginTestCase):
    """conflicts_for: other plans' locks that cover the given paths (SPEC-AIF-12 F6, F10)."""

    def conflicts(self, paths, own, **kwargs):
        return lock_registry.conflicts_for(paths, own, repo=self.b, ttl=0, **kwargs)

    def test_same_path_of_other_plan_conflicts(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        found = self.conflicts(["packages/x/a.py", "packages/x/b.py"], "PLAN-B")
        self.assertEqual([(c.path, c.record.plan) for c in found], [("packages/x/a.py", "PLAN-A")])

    def test_path_spelling_is_normalized(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        found = self.conflicts(["./Packages/X/a.py"], "PLAN-B")
        self.assertEqual(len(found), 1)

    def test_directory_lock_covers_path(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/"])
        self.assertEqual(len(self.conflicts(["packages/x/src/y.py"], "PLAN-B")), 1)
        self.assertEqual(self.conflicts(["packages/xy/y.py"], "PLAN-B"), [])

    def test_contract_lock_covers_domain(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/__init__.py"])
        self.assertEqual(len(self.conflicts(["packages/x/src/y.py"], "PLAN-B")), 1)

    def test_same_domain_other_file_is_not_a_conflict(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        self.assertEqual(self.conflicts(["packages/x/b.py"], "PLAN-B"), [])

    def test_own_plan_is_ignored(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        self.assertEqual(self.conflicts(["packages/x/a.py"], "PLAN-A"), [])
        self.assertEqual(self.conflicts(["packages/x/a.py"], ["PLAN-C", "PLAN-A"]), [])

    def test_no_plan_sees_every_lock(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        self.assertEqual(len(self.conflicts(["packages/x/a.py"], "")), 1)

    def test_expired_lock_is_ignored(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"], now="2026-12-04T10:00:00Z")
        later = datetime(2026, 12, 4, 14, 11, tzinfo=timezone.utc)
        self.assertEqual(self.conflicts(["packages/x/a.py"], "PLAN-B", now=later), [])
        sooner = datetime(2026, 12, 4, 14, 9, tzinfo=timezone.utc)
        self.assertEqual(len(self.conflicts(["packages/x/a.py"], "PLAN-B", now=sooner)), 1)

    def test_lease_uses_the_registry_clock(self):
        """PR 55 review F8: every lease check uses the clock lock-acquire uses (registry_now)."""
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        local = lock_registry.utcnow()
        server = lock_registry.RegistryClock(now=local + timedelta(hours=5), source="server",
                                             skew=timedelta(hours=5))
        with mock.patch.object(lock_registry, "registry_now", return_value=server) as probe:
            self.assertEqual(self.conflicts(["packages/x/a.py"], "PLAN-B"), [])
            self.assertEqual(lock_registry.lease_now(self.b, ttl=0), server.now)
        self.assertTrue(probe.called)

    def test_registry_is_cached_for_60_seconds(self):
        clock = [1000.0]
        def call():
            return lock_registry.conflicts_for(["packages/x/a.py"], "PLAN-B", repo=self.b, clock=lambda: clock[0])
        self.assertEqual(call(), [])
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        clock[0] += 59
        self.assertEqual(call(), [], "a read within 60 s must come from the cache")
        clock[0] += 2
        self.assertEqual(len(call()), 1, "a cache older than 60 s must be refreshed")
        self.assertTrue(os.path.exists(os.path.join(self.b, ".ai", "cache", "lock-registry.json")))

    def test_corrupt_cache_is_refreshed(self):
        lock_registry.acquire(self.a, "PLAN-A", ["packages/x/a.py"])
        os.makedirs(os.path.join(self.b, ".ai", "cache"))
        with open(os.path.join(self.b, ".ai", "cache", "lock-registry.json"), "w", encoding="utf-8") as f:
            f.write("{not json")
        found = lock_registry.conflicts_for(["packages/x/a.py"], "PLAN-B", repo=self.b)
        self.assertEqual(len(found), 1)

    def test_unreachable_registry_raises(self):
        _git(self.b, "remote", "set-url", "origin", os.path.join(self.tmp, "missing.git"))
        with self.assertRaises(lock_registry.RegistryUnavailable):
            self.conflicts(["packages/x/a.py"], "PLAN-B")



ADOPT = os.path.join(SCRIPTS, "lock-adopt.py")
CHECK_LOCKS = os.path.join(SCRIPTS, "check-locks.py")


def _load_script(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _commit_all(cwd, message):
    _git(cwd, "add", "-A")
    _git(cwd, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", message)


class LockAdoptTest(OriginTestCase):
    """make lock-adopt: in_progress plans on origin's branches get registry locks once (SPEC-AIF-12 S6)."""

    def setUp(self):
        super().setUp()
        self.adopt_module = _load_script("lock_adopt", ADOPT)
        self.write(self.a, "README.md", "root\n")
        self.write(self.a, "docs/plans/PLAN-DONE-01.md", _plan_text("PLAN-DONE-01", ["packages/z/c.py"])
                   .replace('status: "in_progress"', 'status: "completed"'))
        _commit_all(self.a, "base")
        _git(self.a, "branch", "-M", "master")
        _git(self.a, "push", "-q", "origin", "HEAD:refs/heads/master")
        self.push_plan("feat-one", "PLAN-ONE-01", ["packages/x/a.py", "packages/x/b.py"])
        self.push_plan("feat-two", "PLAN-TWO-01", ["packages/y/"])

    def write(self, repo, rel, text):
        path = os.path.join(repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def push_plan(self, branch, plan, paths):
        _git(self.a, "checkout", "-q", "-B", branch, "master")
        self.write(self.a, f"docs/plans/{plan}.md", _plan_text(plan, paths))
        _commit_all(self.a, plan)
        _git(self.a, "push", "-q", "origin", f"HEAD:refs/heads/{branch}")
        _git(self.a, "checkout", "-q", "master")

    def adopt(self, **kwargs):
        return self.adopt_module.adopt(self.b, **kwargs)

    def commit_plan_on_master(self, plan, paths):
        self.write(self.a, f"docs/plans/{plan}.md", _plan_text(plan, paths))
        _commit_all(self.a, plan)
        _git(self.a, "push", "-q", "origin", "HEAD:refs/heads/master")

    def test_live_plan_on_master_is_adopted(self):
        """PR 55 re-review R3: docs plans are committed straight to master and are live work."""
        self.commit_plan_on_master("PLAN-DOCS-01", ["docs/guide/a.md"])
        report = self.adopt()
        self.assertEqual(report.adopted.get("PLAN-DOCS-01"), ["docs/guide/a.md"])

    def test_done_plan_on_master_is_not_adopted(self):
        """PR 55 re-review R1/R3: a squash-merged plan marked done is not re-locked."""
        self.commit_plan_on_master("PLAN-MERGED-01", ["packages/m/a.py"])
        lock_registry.mark_done(self.a, "PLAN-MERGED-01")
        self.assertNotIn("PLAN-MERGED-01", self.adopt().adopted)
        self.assertEqual(lock_registry.read_done(self.b), {"PLAN-MERGED-01"})

    def test_adopts_plans_on_two_branches_once(self):
        first = self.adopt()
        self.assertEqual(sorted(first.adopted), ["PLAN-ONE-01", "PLAN-TWO-01"])
        self.assertEqual(sorted(first.adopted["PLAN-ONE-01"]), ["packages/x/a.py", "packages/x/b.py"])
        self.assertEqual(len(self.remote_refs()), 3)
        self.assertEqual(self.plans_holding(), ["PLAN-ONE-01", "PLAN-TWO-01"])
        refs_before = subprocess.run(["git", "for-each-ref", "refs/ai-locks/"], cwd=self.origin,
                                     check=True, capture_output=True, text=True).stdout
        second = self.adopt()
        self.assertEqual(second.adopted, {})
        self.assertEqual(sorted(second.held), ["PLAN-ONE-01", "PLAN-TWO-01"])
        refs_after = subprocess.run(["git", "for-each-ref", "refs/ai-locks/"], cwd=self.origin,
                                    check=True, capture_output=True, text=True).stdout
        self.assertEqual(refs_before, refs_after)  # skipped, not renewed

    def test_records_name_the_plan_branch(self):
        self.adopt()
        registry = lock_registry.read_registry(self.b)
        branches = {entry.record.plan: entry.record.branch for entry in registry.values()}
        self.assertEqual(branches, {"PLAN-ONE-01": "feat-one", "PLAN-TWO-01": "feat-two"})

    def test_ignores_plans_not_in_progress(self):
        self.adopt()
        self.assertNotIn("PLAN-DONE-01", self.plans_holding())

    def test_no_drift_after_adoption(self):
        check_locks = _load_script("check_locks_for_adopt", CHECK_LOCKS)
        _git(self.b, "fetch", "-q", "origin")
        _git(self.b, "checkout", "-q", "-B", "feat-one", "origin/feat-one")

        def drift():
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = check_locks.LockValidator.main(["--root", self.b])
            self.assertEqual(code, 0)
            return [w for w in json.loads(out.getvalue())["metadata"]["warnings"] if "drift" in w]

        self.assertEqual(len(drift()), 1)
        self.adopt()
        self.assertEqual(drift(), [])

    def test_reports_conflict_and_does_not_steal(self):
        old = "2026-01-01T00:00:00Z"  # long expired: acquire would steal it, adopt must not
        lock_registry.acquire(self.a, "PLAN-OTHER-01", ["packages/x/a.py"], now=old)
        report = self.adopt()
        self.assertEqual(len(report.conflicts), 1)
        self.assertIn("packages/x/a.py", report.conflicts[0])
        self.assertIn("PLAN-OTHER-01", report.conflicts[0])
        self.assertEqual(report.adopted["PLAN-ONE-01"], ["packages/x/b.py"])
        registry = lock_registry.read_registry(self.b)
        held = registry[lock_registry.ref_for_key("packages/x/a.py")].record
        self.assertEqual(held.plan, "PLAN-OTHER-01")

    def test_dry_run_pushes_nothing(self):
        report = self.adopt(dry_run=True)
        self.assertEqual(sorted(report.adopted), ["PLAN-ONE-01", "PLAN-TWO-01"])
        self.assertEqual(self.remote_refs(), [])

    def test_cli_exit_codes(self):
        ok = subprocess.run([sys.executable, ADOPT], cwd=self.b, capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("adopted: PLAN-ONE-01 packages/x/a.py", ok.stdout)
        again = subprocess.run([sys.executable, ADOPT], cwd=self.b, capture_output=True, text=True)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn("0 path(s) adopted", again.stdout)
        _git(self.b, "remote", "set-url", "origin", os.path.join(self.tmp, "missing.git"))
        down = subprocess.run([sys.executable, ADOPT], cwd=self.b, capture_output=True, text=True)
        self.assertEqual(down.returncode, 3)


if __name__ == "__main__":
    unittest.main()
