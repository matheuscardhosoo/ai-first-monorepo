#!/usr/bin/env bash
# Claude Code PreToolUse hook (matcher: Edit|Write|MultiEdit). SPEC-AIF-12 F10.
# Reads the tool call JSON on stdin. Only paths under apps/ or packages/ are checked,
# against origin's lock registry (cached in .ai/cache/ for at most 60 s):
#   - locked by another plan  -> exit 2: the edit is denied, stderr names the holder.
#   - locked by this plan     -> exit 0, silent.
#   - not locked by anyone    -> exit 0 with a warning: add the path and re-acquire.
#   - no plan id (.ai/cache/plan-id of the edited worktree, else $AI_PLAN_ID) -> exit 0 with a warning.
# The worktree is the one that holds the edited file (git rev-parse --show-toplevel from
# its folder), not $CLAUDE_PROJECT_DIR: `make agent-start` worktrees live outside it, in
# ../<repo>-wt/<plan-id>, and write their plan id to .ai/cache/plan-id.
# The plan id is what `make agent-start` prints. This hook gates only edits to locked
# paths. Do NOT turn it into a Read, Grep or Bash deny hook (see after-edit.sh).
# Any internal error or an unreachable registry exits 0: a broken hook must not
# break the session. `make check-locks-diff` in CI is the hard gate.

ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." 2>/dev/null && pwd)}"
HOOK_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." 2>/dev/null && pwd)"
INPUT="$(cat 2>/dev/null)" || INPUT=""

HOOK_INPUT="$INPUT" HOOK_ROOT="$ROOT" HOOK_REPO="$HOOK_REPO" python3 -I - <<'PY'
import importlib.util
import json
import os
import subprocess
import sys


def warn(message):
    print(f"before-edit: warning: {message}", file=sys.stderr)
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "additionalContext": message}}))


def worktree_of(full):
    """The git worktree that holds `full` (a file that may not exist yet), or ''."""
    folder = os.path.dirname(full)
    while folder and not os.path.isdir(folder):
        parent = os.path.dirname(folder)
        if parent == folder:
            return ""
        folder = parent
    try:
        top = subprocess.run(["git", "-C", folder, "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return os.path.realpath(top.stdout.strip()) if top.returncode == 0 and top.stdout.strip() else ""


try:
    data = json.loads(os.environ.get("HOOK_INPUT", ""))
    path = data["tool_input"]["file_path"]
    if not isinstance(path, str) or not path:
        sys.exit(0)
    project = os.path.realpath(os.environ["HOOK_ROOT"])
    full = os.path.realpath(path if os.path.isabs(path) else os.path.join(project, path))
    root = worktree_of(full) or project
    rel = os.path.relpath(full, root).replace(os.sep, "/")
    if rel.startswith("../") or not rel.startswith(("apps/", "packages/")):
        sys.exit(0)

    # The edited worktree's own lock rules apply (PR 55 re-review R5); the project's copy is the fallback.
    script = os.path.join(root, ".ai", "scripts", "lock_registry.py")
    if not os.path.isfile(script):
        script = os.path.join(os.environ["HOOK_REPO"], ".ai", "scripts", "lock_registry.py")
    spec = importlib.util.spec_from_file_location("lock_registry", script)
    registry = importlib.util.module_from_spec(spec)
    sys.modules["lock_registry"] = registry
    spec.loader.exec_module(registry)

    plan = registry.current_plan(root)
    if not plan:
        warn(f"no plan id in this worktree, so {rel} was not checked against the lock registry. "
             "Set AI_PLAN_ID to your plan id (make agent-start prints it).")
        sys.exit(0)
    if not registry.has_remote(root):
        sys.exit(0)
    try:
        found = registry.conflicts_for([rel], plan, repo=root)
        mine = registry.owns([rel], plan, repo=root) if not found else []
    except registry.RegistryError as exc:
        warn(f"the lock registry was not checked for {rel}: {exc}")
        sys.exit(0)
    if found:
        holder = found[0].record
        print(f"before-edit: {rel} is locked by {holder.describe()}. Do not edit it: "
              f"stop and report the holder, or wait for {holder.plan} to release it.", file=sys.stderr)
        sys.exit(2)
    if not mine:
        warn(f"{rel} is not locked by {plan}. Add it to locked_files in docs/plans/{plan}.md, "
             f"then run make check-locks and make lock-acquire PLAN={plan}.")
except SystemExit:
    raise
except Exception:
    pass
sys.exit(0)
PY
[ "$?" = 2 ] && exit 2
exit 0
