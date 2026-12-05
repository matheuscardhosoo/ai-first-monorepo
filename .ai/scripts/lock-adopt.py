#!/usr/bin/env python3
"""make lock-adopt [DRY_RUN=1]: give in_progress plans on origin's branches their registry locks once.

SPEC-AIF-12 section 6 (M2), slice S6. Plans that were in progress before the
remote-ref registry went live hold no registry lock, so check-locks reports
drift (F7). This script reads every `docs/plans/PLAN-*.md` on every branch of
`git ls-remote origin 'refs/heads/*'` and, for each plan with
`status: in_progress`, acquires the paths it does not hold yet.

- A path the plan already holds is skipped (not renewed), so a second run changes nothing.
- A path another plan holds is reported as a conflict, even when its lease has
  expired: adoption never steals.
- It reads branches by object id and writes no local ref.
- Plans committed straight to `master` (docs plans) are live work and are adopted.
  A squash merge can leave a finished plan in_progress on master (PR 55 review F5):
  agent-finish then writes `refs/ai-done/<plan>`, and a plan with that marker is skipped.
- A plan that is completed, failed or rolled_back on any branch is finished, even if
  another branch still has an older in_progress copy.

Exit: 0 ok, 1 at least one conflict, 2 local git or plan error,
3 origin unreachable or timed out, 4 origin rejected the push.
"""

import argparse
import importlib.util
import os
import posixpath
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lock_registry  # noqa: E402
from lock_registry import (  # noqa: E402
    LocalGitError,
    LockConflict,
    LockPathError,
    PushRejected,
    RegistryUnavailable,
    _git,
)

PLANS_DIR = "docs/plans"
HEADS = "refs/heads/"
FINISHED = ("completed", "failed", "rolled_back")


def _load_parse_frontmatter():
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check-locks.py")
    spec = importlib.util.spec_from_file_location("check_locks_for_adopt_cli", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.parse_frontmatter, module.FrontmatterError


@dataclass
class RemotePlan:
    plan: str
    branch: str
    agent: str
    paths: List[str] = field(default_factory=list)


@dataclass
class AdoptReport:
    adopted: Dict[str, List[str]] = field(default_factory=dict)  # plan -> paths locked now
    held: List[str] = field(default_factory=list)  # plans that already held every path
    conflicts: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def remote_branches(repo: str, remote: str = "origin") -> List[Tuple[str, str]]:
    """[(branch, sha)] of the remote, sorted by branch name. Raises RegistryUnavailable."""
    listed = _git(repo, ["ls-remote", remote, f"{HEADS}*"], network=True)
    if listed.returncode != 0:
        raise RegistryUnavailable(f"cannot reach '{remote}': {listed.stderr.strip()}")
    pairs = []
    for line in listed.stdout.splitlines():
        if "\t" not in line:
            continue
        sha, ref = line.split("\t", 1)
        if ref.startswith(HEADS):
            pairs.append((ref[len(HEADS):], sha))
    return sorted(pairs)


def _fetch_missing(repo: str, remote: str, shas: List[str]) -> None:
    missing = lock_registry._missing_objects(repo, shas) if shas else []
    if not missing:
        return
    fetched = _git(
        repo,
        ["fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--no-auto-gc", remote, *missing],
        network=True,
    )
    if fetched.returncode != 0:
        raise RegistryUnavailable(f"cannot fetch branches from '{remote}': {fetched.stderr.strip()}")


def in_progress_plans(repo: str, remote: str = "origin") -> Tuple[List[RemotePlan], List[str]]:
    """Every in_progress plan on the remote's branches, and warnings for unreadable plans.

    A plan in progress on several branches is listed once: its paths are the
    union, and the record names the first branch in name order.
    """
    parse, frontmatter_error = _load_parse_frontmatter()
    branches = remote_branches(repo, remote)
    _fetch_missing(repo, remote, [sha for _, sha in branches])
    plans: Dict[str, RemotePlan] = {}
    finished: Set[str] = set(lock_registry.read_done(repo, remote))
    warnings: List[str] = []
    for branch, sha in branches:
        tree = _git(repo, ["ls-tree", "--name-only", sha, f"{PLANS_DIR}/"])
        if tree.returncode != 0:
            raise LocalGitError(f"cannot list {PLANS_DIR} on {branch}: {tree.stderr.strip()}")
        for name in sorted(tree.stdout.splitlines()):
            base = posixpath.basename(name)
            if not (base.startswith("PLAN-") and base.endswith(".md")):
                continue
            shown = _git(repo, ["show", f"{sha}:{name}"])
            if shown.returncode != 0:
                raise LocalGitError(f"cannot read {name} on {branch}: {shown.stderr.strip()}")
            try:
                data = parse(shown.stdout)
            except frontmatter_error as exc:
                warnings.append(f"{branch}:{name}: cannot read the frontmatter: {exc}")
                continue
            if data.get("status") in FINISHED:
                finished.add(base[: -len(".md")])
            if data.get("status") != "in_progress":
                continue
            items = data.get("locked_files", [])
            if not isinstance(items, list):
                warnings.append(f"{branch}:{name}: 'locked_files' is not a list")
                continue
            agent = data.get("agent_id", "")
            plan_id = base[: -len(".md")]
            entry = plans.setdefault(
                plan_id, RemotePlan(plan=plan_id, branch=branch, agent=agent if isinstance(agent, str) else "")
            )
            for item in items:
                path = (item.get("path", "") if isinstance(item, dict) else item).strip()
                if path and path not in entry.paths:
                    entry.paths.append(path)
    return [plans[key] for key in sorted(plans) if key not in finished], warnings


def adopt(repo: str, remote: str = "origin", *, dry_run: bool = False, now: Optional[str] = None) -> AdoptReport:
    """Acquire the missing registry locks of every in_progress plan on the remote's branches."""
    report = AdoptReport()
    plans, report.warnings = in_progress_plans(repo, remote)
    registry = lock_registry.read_registry(repo, remote)
    for plan in plans:
        wanted: List[str] = []
        for path in plan.paths:
            try:
                key = lock_registry.lock_key(path)
            except LockPathError as exc:
                report.warnings.append(f"{plan.plan}: skipped '{path}': {exc}")
                continue
            held = registry.get(lock_registry.ref_for_key(key))
            if held is None:
                wanted.append(path)
            elif held.malformed or held.record.plan != plan.plan:
                holder = "a malformed record" if held.malformed else held.record.describe()
                report.conflicts.append(f"{plan.plan}: {path} is locked by {holder}; not adopted")
        if not wanted:
            if not any(c.startswith(f"{plan.plan}: ") for c in report.conflicts):
                report.held.append(plan.plan)
            continue
        if dry_run:
            report.adopted[plan.plan] = wanted
            continue
        try:
            result = lock_registry.acquire(
                repo, plan.plan, wanted, agent=plan.agent, branch=plan.branch, now=now, remote=remote
            )
        except LockConflict as conflict:
            report.conflicts.append(f"{plan.plan}: {conflict}; nothing adopted for this plan")
            continue
        report.warnings.extend(result.warnings)
        report.adopted[plan.plan] = result.added + result.renewed + result.stolen
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="make lock-adopt", description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print what would be adopted; push nothing")
    args = parser.parse_args(argv)
    top = _git(os.getcwd(), ["rev-parse", "--show-toplevel"])
    if top.returncode != 0:
        print("lock-adopt: not inside a git repository", file=sys.stderr)
        return 2
    try:
        report = adopt(top.stdout.strip(), dry_run=args.dry_run)
    except RegistryUnavailable as exc:  # RegistryTimeout is a subclass
        print(f"lock-adopt: {exc}", file=sys.stderr)
        print("lock-adopt: 'origin' is unreachable. No lock was changed. Retry when it is reachable.", file=sys.stderr)
        return 3
    except PushRejected as exc:
        print(f"lock-adopt: {exc}", file=sys.stderr)
        return 4
    except (LocalGitError, OSError, ValueError) as exc:
        print(f"lock-adopt: {exc}", file=sys.stderr)
        return 2

    verb = "would adopt" if args.dry_run else "adopted"
    for warning in report.warnings:
        print(f"lock-adopt: warning: {warning}", file=sys.stderr)
    for conflict in report.conflicts:
        print(f"lock-adopt: conflict: {conflict}", file=sys.stderr)
    for plan in sorted(report.adopted):
        for path in report.adopted[plan]:
            print(f"{verb}: {plan} {path}")
    total = sum(len(paths) for paths in report.adopted.values())
    summary = "would be adopted" if args.dry_run else "adopted"
    print(f"lock-adopt: {total} path(s) {summary} for {len(report.adopted)} plan(s); "
          f"{len(report.held)} plan(s) already held; {len(report.conflicts)} conflict(s)")
    return 1 if report.conflicts else 0


if __name__ == "__main__":
    sys.exit(main())
