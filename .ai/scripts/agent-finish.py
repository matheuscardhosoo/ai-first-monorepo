#!/usr/bin/env python3
"""make agent-finish PLAN=<id> [STATUS=completed|failed] [FORCE=1] (SPEC-AIF-12 section 1, F5).

1. Refuse a dirty worktree, or a branch with commits that are not on origin. A branch that
   origin deleted (GitHub auto-delete) passes when it is merged; step 2 then pushes nothing.
2. Set the plan's `status` (default `completed`). When it changes, commit the change and
   push it with an explicit refspec to the plan's own branch.
   Run it before the merge so the status lands in the squash commit. After a squash
   merge it warns that master's copy still says in_progress (lock-adopt skips master).
3. Release the plan's locks. A plan with `release_on: "merge"` (public contract, Q3)
   keeps them until its branch is merged.
4. `git worktree remove` when the branch is merged. An unmerged branch keeps its worktree
   unless --force (FORCE=1) is given. The branch itself is never deleted.

Exit 0 ok, 1 refused (dirty or unpushed), 2 usage or local error, 3 origin unreachable,
4 origin rejected a push.
"""

import json
import os
import re
import subprocess
import sys
from typing import Callable, List, Optional, TextIO

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lock_registry  # noqa: E402

NAME = "agent-finish"
STATUSES = ("completed", "failed")


def _git(cwd: str, args: List[str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def gh_pr_merged(branch: str) -> bool:
    """True when GitHub has a merged PR from `branch` (squash merges are not ancestors)."""
    try:
        listed = subprocess.run(
            ["gh", "api", f"repos/{{owner}}/{{repo}}/pulls?state=closed&head={{owner}}:{branch}&per_page=20"],
            check=True, capture_output=True, text=True, timeout=30)
        pulls = json.loads(listed.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return False
    return any(isinstance(p, dict) and p.get("merged_at") for p in pulls)


def find_worktree(repo: str, plan: str) -> Optional[str]:
    """The worktree that holds docs/plans/<plan>.md and is named after the plan."""
    listed = _git(repo, ["worktree", "list", "--porcelain"])
    for line in listed.stdout.splitlines():
        if not line.startswith("worktree "):
            continue
        path = line.split(" ", 1)[1]
        if os.path.basename(path) == plan and os.path.isfile(os.path.join(path, "docs", "plans", f"{plan}.md")):
            return path
    return None


def _frontmatter_value(text: str, key: str) -> str:
    match = re.search(rf'^{key}:\s*"?([^"\n#]*)"?', text, flags=re.MULTILINE)
    return match.group(1).strip() if match else ""


def finish(repo: str, plan: str, *, status: str = "completed", force: bool = False,
           pr_merged: Callable[[str], bool] = gh_pr_merged, remote: str = "origin",
           out: TextIO = sys.stdout) -> int:
    def say(message: str) -> None:
        print(f"{NAME}: {message}", file=out)

    def fail(message: str, code: int) -> int:
        print(f"{NAME}: {message}", file=sys.stderr)
        return code

    if status not in STATUSES:
        return fail(f"STATUS must be one of {', '.join(STATUSES)}", 2)
    wt = find_worktree(repo, plan)
    if wt is None:
        return fail(f"no worktree found for {plan} (git worktree list)", 2)
    branch = _git(wt, ["symbolic-ref", "--short", "-q", "HEAD"]).stdout.strip()
    if not branch:
        return fail(f"{wt} is not on a branch", 2)

    # 1. Dirty or unpushed: refuse, keep everything.
    if _git(wt, ["status", "--porcelain"]).stdout.strip():
        return fail(f"{wt} has uncommitted changes; commit or stash them. Worktree kept.", 1)
    fetched = _git(wt, ["fetch", "--quiet", remote, branch])
    branch_gone = fetched.returncode != 0
    if branch_gone:
        # GitHub deletes the head branch after a merge (AIF-36): merged work counts as pushed.
        _git(wt, ["fetch", "--quiet", remote, "master"])
        on_master = _git(wt, ["merge-base", "--is-ancestor", "HEAD", f"{remote}/master"]).returncode == 0
        if not (on_master or pr_merged(branch)):
            return fail(f"branch {branch} is not on {remote} (push it first). Worktree kept.", 1)
    else:
        ahead = _git(wt, ["rev-list", "--count", "FETCH_HEAD..HEAD"]).stdout.strip()
        if ahead != "0":
            return fail(f"{ahead or '?'} commit(s) on {branch} are not pushed. Worktree kept.", 1)

    # 2. Plan status: commit and push the change to the plan's own branch. A merged branch
    #    that origin deleted gets no push: that would re-create it, and master has the plan.
    plan_rel = os.path.join("docs", "plans", f"{plan}.md")
    plan_path = os.path.join(wt, plan_rel)
    with open(plan_path, encoding="utf-8") as f:
        text = f.read()
    if branch_gone:
        say(f"{branch} is merged and deleted on {remote}: plan status not pushed")
    elif _frontmatter_value(text, "status") != status:
        text = re.sub(r"^status:.*$", f'status: "{status}"', text, count=1, flags=re.MULTILINE)
        with open(plan_path, "w", encoding="utf-8") as f:
            f.write(text)
        ident = plan[len("PLAN-"):].rsplit("-", 1)[0] if plan.startswith("PLAN-") else plan
        committed = _git(wt, ["commit", "-q", "-m", f"{ident}: Set plan status to {status}", "--", plan_rel])
        if committed.returncode != 0:
            return fail(f"cannot commit the plan status: {committed.stderr.strip()}", 2)
        pushed = _git(wt, ["push", "-q", remote, f"HEAD:refs/heads/{branch}"])
        if pushed.returncode != 0:
            code = 4 if "rejected" in pushed.stderr else 3
            return fail(f"cannot push the plan status to {remote}/{branch}: {pushed.stderr.strip()}", code)
        say(f"{plan} status: {status} (pushed to {remote}/{branch})")

    # 3. Merged? An ancestor of origin/master, or a merged PR (squash merge).
    _git(wt, ["fetch", "--quiet", remote, "master"])
    merged = _git(wt, ["merge-base", "--is-ancestor", "HEAD", f"{remote}/master"]).returncode == 0
    merged = merged or pr_merged(branch)
    if merged:
        on_master = _git(wt, ["show", f"{remote}/master:{plan_rel}"])
        if on_master.returncode == 0 and _frontmatter_value(on_master.stdout, "status") == "in_progress":
            # Squash-merged before agent-finish ran: master keeps the in_progress copy.
            # A done marker (refs/ai-done/<plan>) tells check-locks and lock-adopt that the
            # plan is finished; a docs PR still fixes the record on master.
            try:
                lock_registry.mark_done(wt, plan, remote=remote)
            except lock_registry.RegistryUnavailable as exc:
                return fail(f"{exc}; cannot record {plan} as done, retry make agent-finish PLAN={plan}", 3)
            except lock_registry.RegistryError as exc:
                return fail(f"cannot record {plan} as done: {exc}", 4)
            say(f"warning: {remote}/master still has {plan} with status in_progress (merged before "
                f"agent-finish). Recorded {lock_registry.DONE_PREFIX}{plan}, so check-locks and lock-adopt "
                f"treat it as finished; open a docs PR that sets it to {status}.")

    if _frontmatter_value(text, "release_on") == "merge" and not merged:
        say(f"{plan} has release_on: merge and {branch} is not merged; locks kept")
    else:
        try:
            for path in lock_registry.release(wt, plan, remote=remote):
                say(f"released: {path}")
        except lock_registry.RegistryUnavailable as exc:
            return fail(f"{exc}; locks kept, retry make agent-finish PLAN={plan}", 3)
        except lock_registry.PushRejected as exc:
            return fail(f"{exc}; run make locks", 4)
        except lock_registry.RegistryError as exc:
            return fail(str(exc), 2)

    # 4. Remove the worktree when merged or forced.
    if not (merged or force):
        say(f"{branch} is not merged: worktree kept at {wt} (FORCE=1 removes it)")
        return 0
    removed = _git(repo, ["worktree", "remove", wt])
    if removed.returncode != 0:
        return fail(f"git worktree remove failed: {removed.stderr.strip()}", 2)
    say(f"worktree removed: {wt} (branch {branch} kept)")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    force = "--force" in args
    args = [a for a in args if a != "--force"]
    status = "completed"
    for arg in list(args):
        if arg.startswith("--status="):
            status = arg.split("=", 1)[1] or "completed"
            args.remove(arg)
    if len(args) != 1 or not args[0].strip():
        print(f"usage: make {NAME} PLAN=<PLAN-ID> [STATUS=completed|failed] [FORCE=1]", file=sys.stderr)
        return 2
    plan = os.path.splitext(os.path.basename(args[0].strip()))[0]
    common = _git(os.getcwd(), ["rev-parse", "--path-format=absolute", "--git-common-dir"])
    if common.returncode != 0:
        print(f"{NAME}: not inside a git repository", file=sys.stderr)
        return 2
    main_checkout = os.path.dirname(common.stdout.strip().rstrip("/"))
    return finish(main_checkout, plan, status=status, force=force)


if __name__ == "__main__":
    sys.exit(main())
