#!/usr/bin/env python3
"""make unlock PLAN=<id> [FORCE=1]: clear a plan's locks in origin's registry (SPEC-AIF-12 section 4).

1. Print the holder of every lock of the plan.
2. A live lease (not past lease_until) needs --force (FORCE=1) and the plan id typed
   on stdin. Only a human passes --force; an agent never does.
3. Delete the plan's refs with a compare-and-swap on the values printed in step 1,
   then print the journal line that sets the plan to `status: failed`.

Exit 0 ok or nothing to do, 1 refused, 2 usage or local git error, 3 origin
unreachable, 4 origin rejected the push (a lock changed since it was read).
"""

import os
import sys
from typing import List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lock_registry  # noqa: E402
from locks import duration  # noqa: E402

NAME = "unlock"


def last_commit(repo: str, branch: str) -> str:
    """Commit time of the holder's branch tip, from origin's copy first, else the local branch."""
    if not branch:
        return "?"
    for ref in (f"refs/remotes/origin/{branch}", f"refs/heads/{branch}"):
        shown = lock_registry._git(repo, ["log", "-1", "--format=%cI", ref, "--"])
        if shown.returncode == 0 and shown.stdout.strip():
            return shown.stdout.strip()
    return "?"


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    force = "--force" in args
    args = [arg for arg in args if arg != "--force"]
    if len(args) != 1 or not args[0].strip():
        print(f"usage: make {NAME} PLAN=<PLAN-ID> [FORCE=1]", file=sys.stderr)
        return 2
    plan = os.path.splitext(os.path.basename(args[0].strip()))[0]
    top = lock_registry._git(os.getcwd(), ["rev-parse", "--show-toplevel"])
    if top.returncode != 0:
        print(f"{NAME}: not inside a git repository", file=sys.stderr)
        return 2
    repo = top.stdout.strip()

    try:
        now = lock_registry.registry_now(repo).now
        owned = lock_registry.owned_entries(lock_registry.read_registry(repo), plan)
        if not owned:
            print(f"{NAME}: {plan} holds no lock")
            return 0
        live = False
        for entry in owned:
            record = entry.record
            acquired = lock_registry.parse_time(record.acquired_at)
            state = lock_registry.lock_state(record, now, plan_known=True)
            live = live or state in ("live", "expiring")
            print(
                f"holder: {record.path}  plan {record.plan}  agent {record.agent or '?'}  "
                f"host {record.host or '?'}  age {duration(now - acquired if acquired else None)}  "
                f"lease_until {record.lease_until or '?'}  branch {record.branch or '?'}  "
                f"last commit {last_commit(repo, record.branch)}  state {state}"
            )
        if live:
            if not force:
                print(
                    f"{NAME}: refused: {plan} has a live lease. Only a human may clear it: "
                    f"make unlock PLAN={plan} FORCE=1 (an agent never passes FORCE=1).",
                    file=sys.stderr,
                )
                return 1
            print(f"{NAME}: type the plan id ({plan}) to delete its live locks: ", end="", file=sys.stderr, flush=True)
            typed = sys.stdin.readline().strip()
            if typed != plan:
                print(f"\n{NAME}: refused: confirmation did not match {plan}; no lock was changed.", file=sys.stderr)
                return 1
        released = lock_registry.delete_entries(repo, owned, verb="unlock")
    except lock_registry.RegistryUnavailable as exc:
        print(f"{NAME}: {exc}", file=sys.stderr)
        return 3
    except lock_registry.PushRejected as exc:
        print(f"{NAME}: {exc}", file=sys.stderr)
        print(f"{NAME}: a lock changed since it was read (heartbeat or steal); no lock was changed. "
              f"Run make locks, then make unlock again.", file=sys.stderr)
        return 4
    except lock_registry.RegistryError as exc:
        print(f"{NAME}: {exc}", file=sys.stderr)
        return 2

    for path in released:
        print(f"released: {path}")
    branches = sorted({entry.record.branch for entry in owned if entry.record.branch}) or ["?"]
    print(f"{NAME}: {plan} holds no lock now.")
    print(f"{NAME}: on branch {', '.join(branches)}, set docs/plans/{plan}.md to status: failed and add:")
    print(f"- {lock_registry.format_time(now)} · unlock · human cleared the registry locks · next: resume or discard the worktree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
