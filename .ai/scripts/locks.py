#!/usr/bin/env python3
"""make locks: read-only table of origin's lock registry (SPEC-AIF-12 section 4, slice S2).

Columns: path, plan, agent, host, age, time left, state. States:
- live: lease ends in more than 30 minutes
- expiring: lease ends within 30 minutes
- expired: lease ended (another plan may steal it 10 minutes later)
- orphan: no plan file for the lock's plan in the working tree or on any local or remote-tracking branch (F4)

Exit 0 ok, 2 local git error, 3 origin unreachable.
"""

import os
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lock_registry  # noqa: E402

HEADER = ["PATH", "PLAN", "AGENT", "HOST", "AGE", "LEFT", "STATE"]


def plan_file(plan: str) -> str:
    return f"docs/plans/{plan}.md"


def known_plans(repo: str, plans: Set[str]) -> Set[str]:
    """Plans that have a plan file in the working tree or on any local or remote-tracking branch."""
    known = {plan for plan in plans if os.path.isfile(os.path.join(repo, plan_file(plan)))}
    remaining = sorted(plans - known)
    if not remaining:
        return known
    listed = lock_registry._git(repo, ["for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes"])
    if listed.returncode != 0:
        raise lock_registry.LocalGitError(f"git for-each-ref failed: {listed.stderr.strip()}")
    refs = [ref for ref in listed.stdout.splitlines() if ref and not ref.endswith("/HEAD")]
    queries = [(plan, f"{ref}:{plan_file(plan)}") for plan in remaining for ref in refs]
    if not queries:
        return known
    checked = lock_registry._git(repo, ["cat-file", "--batch-check"], stdin="".join(q + "\n" for _, q in queries))
    if checked.returncode != 0:
        raise lock_registry.LocalGitError(f"git cat-file --batch-check failed: {checked.stderr.strip()}")
    for (plan, _), line in zip(queries, checked.stdout.splitlines()):
        if not line.endswith(" missing"):
            known.add(plan)
    return known


def duration(delta: Optional[timedelta]) -> str:
    """Render a duration as `3h05m`, with `-` for a negative one and `?` when unknown."""
    if delta is None:
        return "?"
    sign = "-" if delta < timedelta(0) else ""
    minutes = int(abs(delta).total_seconds() // 60)
    return f"{sign}{minutes // 60}h{minutes % 60:02d}m"


def rows(registry: Dict[str, lock_registry.RegistryEntry], now: datetime, known: Set[str]) -> List[List[str]]:
    table = []
    for entry in sorted(registry.values(), key=lambda e: (e.record.path or e.ref)):
        record = entry.record
        acquired = lock_registry.parse_time(record.acquired_at)
        lease_until = lock_registry.parse_time(record.lease_until)
        table.append([
            record.path or entry.ref,
            record.plan or "?",
            record.agent or "?",
            record.host or "?",
            duration(now - acquired if acquired else None),
            duration(lease_until - now if lease_until else None),
            lock_registry.lock_state(record, now, plan_known=record.plan in known),
        ])
    return table


def render(table: List[List[str]]) -> str:
    widths = [max(len(row[i]) for row in [HEADER, *table]) for i in range(len(HEADER))]
    lines = ["  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip() for row in [HEADER, *table]]
    return "\n".join(lines)


def main() -> int:
    top = lock_registry._git(os.getcwd(), ["rev-parse", "--show-toplevel"])
    if top.returncode != 0:
        print("locks: not inside a git repository", file=sys.stderr)
        return 2
    repo = top.stdout.strip()
    try:
        clock = lock_registry.registry_now(repo)
        registry = lock_registry.read_registry(repo)
        if not registry:
            print("locks: no locks in the registry")
            return 0
        known = known_plans(repo, {entry.record.plan for entry in registry.values() if entry.record.plan})
    except lock_registry.RegistryUnavailable as exc:
        print(f"locks: {exc}", file=sys.stderr)
        return 3
    except lock_registry.RegistryError as exc:
        print(f"locks: {exc}", file=sys.stderr)
        return 2
    print(render(rows(registry, clock.now, known)))
    if clock.skew_warning():
        print(f"locks: warning: local clock differs from the registry's by {duration(clock.skew)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
