#!/usr/bin/env python3
"""
Multi-Agent Execution Plan File Lock Auditor.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Enforces:
- File Lock Collision Gate: Active in_progress execution plans (docs/plans/*.md) must not lock overlapping files.
- Registry Gate (SPEC-AIF-12): a path locked in `origin`'s refs/ai-locks/* by another plan collides
  with a local in_progress plan. Paths compare by normalized, case-folded key.

- Registry records: a lock ref whose commit is not a JSON owner record is a violation.
- Overlaps (SPEC-AIF-12 section 3): a directory lock (path ending in `/`) collides with every path
  below it, by whole segments; a public-contract file at a domain root (`index.ts`, `api.go`,
  `__init__.py`) collides with every other plan's path in that domain.

Warnings (exit 0, one stderr line each, also in metadata.warnings): no `origin` remote, an
unreachable registry, drift (an in_progress plan with no registry lock), two plans that change
different files in one domain, a `mode: shared-read` lock (not enforced), and a registry lock
past its lease plus grace (expired: `make lock-acquire` takes it over, so it never fails the
check). An unreachable registry does not block a commit; `make lock-acquire` is the step that
fails closed. Lease times come from lock_registry.lease_now, the clock lock-acquire uses.

`--diff BASE` (`make check-locks-diff`, SPEC-AIF-12 F6/F10) checks only the paths the
branch changes since its merge base with BASE: a path that another plan locks in the
registry (lock_registry.conflicts_for) is a violation. Own plans are $AI_PLAN_ID and
every docs/plans/PLAN-*.md the diff touches. In CI (`CI` or `GITHUB_ACTIONS` is true) an
unreadable registry or a missing `origin` is a violation (fail closed); locally it is a warning.
"""

import argparse
import os
import glob
import re
import subprocess
import sys
from typing import Dict, List, Optional, Set, Tuple, Union

# Ensure script can locate base validator
current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(os.path.dirname(current_dir))
common_dir = os.path.join(repo_root, "packages", "common")
if common_dir not in sys.path:
    sys.path.insert(0, common_dir)
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from agentic_validator import BaseAgenticValidator  # noqa: E402 (needs sys.path above)
import lock_registry  # noqa: E402 (needs sys.path above)

LockItem = Union[str, Dict[str, str]]
FrontmatterValue = Union[str, List[LockItem]]

PARSE_RULE = "Plan frontmatter must be parseable"
PATH_RULE = "Lock paths must stay inside the repository"
COLLISION_RULE = "Multi-Agent Concurrency Invariant"
RECORD_RULE = "Lock registry records must be valid"
_KEY_VALUE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(?:\s+(.*))?$")


class FrontmatterError(ValueError):
    """Raised when a plan's frontmatter does not match the template shape."""


def _scalar(raw: str) -> str:
    """Return a scalar value without quotes and without a trailing '# comment'."""
    raw = raw.strip()
    if raw[:1] in ("'", '"'):
        end = raw.find(raw[0], 1)
        if end == -1:
            raise FrontmatterError(f"unterminated quote in value: {raw}")
        return raw[1:end]
    hash_at = raw.find(" #")
    if hash_at != -1:
        raw = raw[:hash_at]
    return "" if raw.startswith("#") else raw.strip()


def parse_frontmatter(content: str) -> Dict[str, FrontmatterValue]:
    """Parse the frontmatter shape of .ai/templates/03-execution-plan.md.

    Supports scalar 'key: value' lines and lists whose items are either
    '- "path"' or '- path: "..."' with optional indented sub-keys.
    Raises FrontmatterError on anything else.
    """
    lines = content.splitlines()
    if not lines or lines[0].strip() != "---":
        raise FrontmatterError("file does not start with '---'")
    try:
        close = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise FrontmatterError("frontmatter has no closing '---'") from None

    data: Dict[str, FrontmatterValue] = {}
    list_key = None  # key whose value is the list being read
    current: Union[Dict[str, str], None] = None  # dict item being read

    for number, line in enumerate(lines[1:close], start=2):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indented = line[0] in (" ", "\t")

        if not indented:
            match = _KEY_VALUE.match(stripped)
            if not match:
                raise FrontmatterError(f"line {number}: expected 'key: value'")
            key, value = match.group(1), _scalar(match.group(2) or "")
            current = None
            if value:
                data[key] = value
                list_key = None
            else:
                data[key] = []
                list_key = key
            continue

        if list_key is None:
            raise FrontmatterError(f"line {number}: indented line outside a list")
        items = data[list_key]
        assert isinstance(items, list)

        if stripped.startswith("- ") or stripped == "-":
            body = stripped[1:].strip()
            match = _KEY_VALUE.match(body)
            if match and body[:1] not in ("'", '"'):
                current = {match.group(1): _scalar(match.group(2) or "")}
                items.append(current)
            else:
                value = _scalar(body)
                if not value:
                    raise FrontmatterError(f"line {number}: empty list item")
                current = None
                items.append(value)
            continue

        match = _KEY_VALUE.match(stripped)
        if current is None or not match:
            raise FrontmatterError(f"line {number}: unexpected line in list '{list_key}'")
        current[match.group(1)] = _scalar(match.group(2) or "")

    return data


class LockValidator(BaseAgenticValidator):
    rule_name: str = "Multi-agent file lock collision"
    validator_name: str = "check_locks"

    @classmethod
    def create_parser(cls) -> argparse.ArgumentParser:
        parser = super().create_parser()
        parser.add_argument("--diff", metavar="BASE", default=None,
                            help="Check only the branch diff since BASE against the lock registry")
        return parser

    def execute_validation(self):
        base = getattr(self.args, "diff", None)
        if base:
            self.check_diff(base)
            return
        plans_dir = os.path.join(self.repo_root, "docs", "plans")
        active_locks: Dict[str, Tuple[str, str]] = {}  # key -> (path as written, plan file)
        plan_keys: Dict[str, Dict[str, str]] = {}  # plan id -> {key: path as written}
        self.plan_dirs: Dict[str, Set[str]] = {}  # plan id -> keys locked as directories
        warnings: List[str] = []
        plan_files = sorted(glob.glob(os.path.join(plans_dir, "PLAN-*.md")))
        active: Dict[str, Tuple[str, List[object]]] = {}  # plan id -> (plan file, locked_files)

        for p in plan_files:
            rel_p = os.path.relpath(p, self.repo_root).replace(os.sep, "/")
            self.checked_count += 1

            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = parse_frontmatter(f.read())
                locked_files = data.get("locked_files", [])
                if not isinstance(locked_files, list):
                    raise FrontmatterError("'locked_files' must be a list")
            except (OSError, UnicodeDecodeError, FrontmatterError) as exc:
                self.add_violation(
                    file=rel_p,
                    rule=PARSE_RULE,
                    message=f"Cannot read plan frontmatter: {exc}",
                    fix="Fix the frontmatter so it matches .ai/templates/03-execution-plan.md.",
                )
                continue

            if data.get("status") != "in_progress":
                continue
            active[os.path.splitext(os.path.basename(p))[0]] = (rel_p, locked_files)

        entries = self.read_registry(warnings)
        for plan_id in sorted(self.done_plans(active, entries, warnings)):
            warnings.append(
                f"{plan_id} is in_progress here but origin records it as done "
                f"({lock_registry.DONE_PREFIX}{plan_id}, written by agent-finish after a squash merge); "
                "its locks are ignored. Set it to completed in a docs PR."
            )
            del active[plan_id]

        for plan_id, (rel_p, locked_files) in sorted(active.items()):
            keys = plan_keys.setdefault(plan_id, {})
            dirs = self.plan_dirs.setdefault(plan_id, set())
            for item in locked_files:
                path = item.get("path", "") if isinstance(item, dict) else item
                if isinstance(item, dict) and item.get("mode", "").strip() == "shared-read":
                    warnings.append(
                        f"{plan_id} locks '{path.strip()}' with mode: shared-read, which is not enforced; "
                        "it is held as exclusive (SPEC-AIF-12 section 3)"
                    )
                clean_path = path.strip().replace(os.sep, "/")
                if not clean_path:
                    self.add_violation(
                        file=rel_p,
                        rule=PARSE_RULE,
                        message="A 'locked_files' item has no path.",
                        fix="Give every locked_files item a 'path'.",
                    )
                    continue
                try:
                    key = lock_registry.lock_key(clean_path)
                except lock_registry.LockPathError as exc:
                    self.add_violation(
                        file=rel_p,
                        rule=PATH_RULE,
                        message=str(exc),
                        fix="Lock a path relative to the repository root, outside .git/.",
                    )
                    continue
                keys.setdefault(key, clean_path)
                if lock_registry.is_directory_path(clean_path):
                    dirs.add(key)
                if key in active_locks:
                    other_path, other_plan = active_locks[key]
                    if other_plan == rel_p:
                        continue
                    self.add_violation(
                        file=clean_path,
                        rule=COLLISION_RULE,
                        message=f"Collision: file is locked by both '{other_plan}' and '{rel_p}'",
                        fix=f"File '{other_path}' is already locked by active plan '{other_plan}'. Wait for plan completion or release lock before modifying.",
                    )
                else:
                    active_locks[key] = (clean_path, rel_p)

        self.check_local_overlaps(plan_keys, warnings)
        registry_plans = self.check_registry(plan_keys, entries, warnings)
        warnings = [" ".join(warning.split()) for warning in warnings]  # one line each
        for warning in warnings:
            print(f"check-locks: warning: {warning}", file=sys.stderr)

        self.metadata["active_locks_count"] = len(active_locks)
        self.metadata["active_locks"] = sorted(path for path, _ in active_locks.values())
        self.metadata["compared_plans"] = len(set(plan_keys) | registry_plans)
        self.metadata["warnings"] = warnings

    def _overlap_violation(self, path: str, holder: str, mine: str) -> None:
        self.add_violation(
            file=path,
            rule=COLLISION_RULE,
            message=(
                f"Collision: '{path}' of '{mine}' overlaps a directory or public-contract lock of {holder}"
            ),
            fix=f"Do not edit '{path}'. Wait for the other plan to finish, or ask a human.",
        )

    def check_local_overlaps(self, plan_keys: Dict[str, Dict[str, str]], warnings: List[str]) -> None:
        """Directory, public-contract (conflict) and same-domain (warning) overlaps between local plans.

        Identical keys are reported by the per-key collision check in execute_validation.
        """
        plans = sorted(plan_keys)
        for i, plan_a in enumerate(plans):
            for plan_b in plans[i + 1:]:
                domains: Set[str] = set()
                for key_a in sorted(plan_keys[plan_a]):
                    for key_b, path_b in sorted(plan_keys[plan_b].items()):
                        if key_a == key_b:
                            continue
                        level = lock_registry.overlap(
                            key_a, key_a in self.plan_dirs.get(plan_a, set()),
                            key_b, key_b in self.plan_dirs.get(plan_b, set()),
                        )
                        if level == "conflict":
                            self._overlap_violation(path_b, f"'{plan_a}'", plan_b)
                        elif level == "warning":
                            domains.add(lock_registry.domain_of(key_a))
                for domain in sorted(domains):
                    warnings.append(lock_registry.domain_warning(domain, plan_a, plan_b))

    def read_registry(self, warnings: List[str]) -> Optional[Dict[str, "lock_registry.RegistryEntry"]]:
        """origin's lock refs, or None (with a warning) when there is no origin or it is unreachable."""
        if not lock_registry.has_remote(self.repo_root):
            self.metadata["registry"] = "skipped"
            warnings.append("no 'origin' remote: the lock registry was not checked.")
            return None
        try:
            return lock_registry.read_registry(self.repo_root)
        except lock_registry.RegistryUnavailable as exc:
            self.metadata["registry"] = "unavailable"
            warnings.append(f"the lock registry was not checked: {exc}")
        except lock_registry.RegistryError as exc:
            self.metadata["registry"] = "error"
            warnings.append(f"the lock registry was not checked (local git error): {exc}")
        return None

    def done_plans(self, active: Dict[str, Tuple[str, List[object]]],
                   entries: Optional[Dict[str, "lock_registry.RegistryEntry"]], warnings: List[str]) -> Set[str]:
        """Local in_progress plans that origin records as done (refs/ai-done/*, PR 55 re-review R1).

        It costs one ls-remote, so it is read only when a done plan could matter: two or more
        local plans (a collision is possible) or a plan with no registry lock (drift).
        """
        if entries is None or not active:
            return set()
        held = {e.record.plan for e in entries.values() if not e.malformed}
        if len(active) < 2 and all(plan in held for plan in active):
            return set()
        try:
            return lock_registry.read_done(self.repo_root) & set(active)
        except lock_registry.RegistryError as exc:
            warnings.append(f"done markers were not checked: {exc}")
            return set()

    def check_registry(self, plan_keys: Dict[str, Dict[str, str]],
                       entries: Optional[Dict[str, "lock_registry.RegistryEntry"]], warnings: List[str]) -> Set[str]:
        """Compare local in_progress plans with origin's lock refs. Returns the registry's plan ids."""
        if entries is None:
            return set()

        self.metadata["registry"] = "ok"
        # Locks past lease + GRACE are free: lock-acquire steals them, so they only warn here.
        # The time comes from the same clock lock-acquire uses (lock_registry.lease_now).
        now = lock_registry.lease_now(self.repo_root)  # cached 60 s: no extra ls-remote per run
        expired = sorted(e.ref for e in entries.values()
                         if not e.malformed and lock_registry.stealable(e.record, now))
        for ref in expired:
            record = entries[ref].record
            warnings.append(f"expired: registry lock {record.describe()} on '{record.path}' is past its lease; "
                            "lock-acquire takes it over, a human can clear it with make unlock")
        for entry in sorted(entries.values(), key=lambda e: e.ref):
            if entry.malformed:
                self.add_violation(
                    file=entry.ref,
                    rule=RECORD_RULE,
                    message=f"Lock commit {entry.sha[:12]} has no JSON owner record with a plan and a path.",
                    fix=f"Ask a human to inspect it with 'git fetch origin {entry.ref}' and delete it with 'git push origin :{entry.ref}'.",
                )
        for plan_id in sorted(plan_keys):
            missing = 0
            shared: Set[Tuple[str, str]] = set()  # (domain, other plan) pairs for warnings
            for key, path in sorted(plan_keys[plan_id].items()):
                ref = lock_registry.ref_for_key(key)
                for other in sorted(entries.values(), key=lambda e: e.ref):
                    if other.malformed or other.record.plan == plan_id or other.ref == ref or other.ref in expired:
                        continue
                    other_key = other.record.key or lock_registry.lock_key(other.record.path)
                    level = lock_registry.overlap(
                        key, key in self.plan_dirs.get(plan_id, set()),
                        other_key, other.record.directory == "true",
                    )
                    if level == "conflict":
                        self._overlap_violation(path, f"registry lock {other.record.describe()}", plan_id)
                    elif level == "warning":
                        shared.add((lock_registry.domain_of(key), other.record.plan))
                held = entries.get(ref)
                if held is None:
                    missing += 1
                elif not held.malformed and held.record.plan != plan_id and held.ref not in expired:
                    self.add_violation(
                        file=path,
                        rule=COLLISION_RULE,
                        message=f"Collision: file is locked in the registry by {held.record.describe()} and by local plan '{plan_id}'",
                        fix=f"Do not edit '{path}'. Wait for '{held.record.plan}' to release it, or ask a human.",
                    )
            for domain, other_plan in sorted(shared):
                warnings.append(lock_registry.domain_warning(domain, other_plan, plan_id))
            if missing:
                warnings.append(
                    f"drift: {plan_id} locks {missing} path(s) with no registry lock; run make lock-acquire PLAN={plan_id}"
                )
        return {entry.record.plan for entry in entries.values() if not entry.malformed}

    def _git(self, *args: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run(["git", *args], cwd=self.repo_root, capture_output=True, text=True,
                              timeout=60, check=False)

    def _registry_unchecked(self, warnings: List[str], reason: str) -> None:
        """An unread registry: a violation in CI (fail closed), a warning on a laptop (offline work)."""
        if in_ci():
            self.add_violation(
                file=".",
                rule=COLLISION_RULE,
                message=f"The branch diff was not checked against the lock registry in CI: {reason}",
                fix="Make origin's refs/ai-locks/* readable from CI (git ls-remote origin 'refs/ai-locks/*'), "
                    "then re-run the job.",
            )
        else:
            warnings.append(f"the branch diff was not checked against the lock registry: {reason}")

    def check_diff(self, base: str) -> None:
        """Paths changed since the merge base with `base` that another plan locks: violations.

        This is the hard gate. In CI (`CI` or `GITHUB_ACTIONS` is true) an unreadable
        registry fails closed; locally it is one warning, so offline work is not blocked.
        """
        warnings: List[str] = []
        self.metadata["base"] = base
        merge_base = self._git("merge-base", base, "HEAD")
        if merge_base.returncode != 0:
            self.add_violation(
                file=".",
                rule=COLLISION_RULE,
                message=f"Cannot diff against '{base}': {merge_base.stderr.strip() or 'no merge base'}",
                fix="Fetch it (git fetch origin) or pass another base: make check-locks-diff BASE=<ref>.",
            )
            return
        listed = self._git("diff", "--name-only", "-z", "--no-renames", merge_base.stdout.strip(), "HEAD")
        paths = sorted(p for p in listed.stdout.split("\0") if p)
        self.checked_count = len(paths)
        self.metadata["diff_paths"] = len(paths)
        own = {lock_registry.current_plan(self.repo_root)}
        own.update(os.path.splitext(os.path.basename(p))[0] for p in paths
                   if p.startswith("docs/plans/PLAN-") and p.endswith(".md"))
        own.discard("")
        self.metadata["own_plans"] = sorted(own)
        if paths and not lock_registry.has_remote(self.repo_root):
            self.metadata["registry"] = "skipped"
            self._registry_unchecked(warnings, "no 'origin' remote")
        elif paths:
            try:
                found = lock_registry.conflicts_for(paths, own, repo=self.repo_root, ttl=0)
                self.metadata["registry"] = "ok"
            except lock_registry.RegistryError as exc:
                self.metadata["registry"] = "unavailable"
                self._registry_unchecked(warnings, str(exc))
                found = []
            for conflict in found:
                self.add_violation(
                    file=conflict.path,
                    rule=COLLISION_RULE,
                    message=f"Collision: this branch changes '{conflict.path}', locked in the registry by "
                            f"{conflict.record.describe()}",
                    fix=f"Revert the change to '{conflict.path}', or wait for '{conflict.record.plan}' to "
                        "release it. If the lock is stale, ask a human (make unlock).",
                )
        warnings = [" ".join(warning.split()) for warning in warnings]
        for warning in warnings:
            print(f"check-locks: warning: {warning}", file=sys.stderr)
        self.metadata["warnings"] = warnings


def in_ci() -> bool:
    """True on a CI runner: GitHub Actions sets GITHUB_ACTIONS=true, most others set CI=true."""
    return any(os.environ.get(name, "").strip().lower() in ("true", "1") for name in ("CI", "GITHUB_ACTIONS"))


if __name__ == "__main__":
    sys.exit(LockValidator.main())
