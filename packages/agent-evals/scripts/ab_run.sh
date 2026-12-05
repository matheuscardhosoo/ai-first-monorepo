#!/usr/bin/env bash
# One real-agent A/B run (AIF-10). Costs money: `make eval-agents` gates it behind CONFIRM=1.
#
# Usage: ab_run.sh <arm> <task_id> <run_n>
#   arm: none | router | router+codegraph
#
# Runs `claude -p` on the task prompt inside a detached git worktree of HEAD (so the
# agent's edits never touch your checkout), with only the arm's MCP servers
# (--strict-mcp-config). The worktree shares this repo's remotes, so `git push` is
# denied to the agent. The worktree is removed afterwards.
#
# Env: MODEL (sonnet) · BUDGET (1, USD per run) · TIMEOUT_S (600)
#      OUT_DIR (packages/agent-evals/out) · CLAUDE_BIN (claude)
#
# Writes OUT_DIR/<arm>/<task_id>/<run_n>.{jsonl,exit,stderr,changes,mcp.json}
# and, for edit tasks, <run_n>.verify (exit code of the task's verify_cmd).
# Exit: 0 ran (whatever the agent did) · 2 bad arguments · 3 arm cannot run here.

set -u

SKIP_EXIT=3
if [ $# -ne 3 ]; then
  echo "Usage: $0 <none|router|router+codegraph> <task_id> <run_n>" >&2
  exit 2
fi
ARM="$1"
TASK="$2"
RUN_N="$3"

case "$ARM" in
  none|router|router+codegraph) ;;
  *) echo "error: unknown arm '$ARM' (none | router | router+codegraph)" >&2; exit 2 ;;
esac
case "$RUN_N" in
  ''|*[!0-9]*) echo "error: run_n must be a number" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
MODEL="${MODEL:-sonnet}"
BUDGET="${BUDGET:-1}"
TIMEOUT_S="${TIMEOUT_S:-600}"
OUT_DIR="${OUT_DIR:-$ROOT/packages/agent-evals/out}"
CLAUDE_BIN="${CLAUDE_BIN:-claude}"

py() { PYTHONPATH="$ROOT/packages/agent-evals${PYTHONPATH:+:$PYTHONPATH}" python3 "$ROOT/packages/agent-evals/agent_evals/ab_eval.py" "$@"; }

if ! PROMPT="$(py task-field "$TASK" prompt)"; then exit 2; fi
KIND="$(py task-field "$TASK" kind)"
VERIFY_CMD="$(py task-field "$TASK" verify_cmd)"

if [ "$ARM" = "router+codegraph" ] && ! command -v codegraph >/dev/null 2>&1; then
  echo "SKIP: arm router+codegraph: codegraph is not installed (see docs/code-intelligence.md)"
  exit "$SKIP_EXIT"
fi
if ! command -v "$CLAUDE_BIN" >/dev/null 2>&1; then
  echo "error: '$CLAUDE_BIN' not found; install Claude Code or set CLAUDE_BIN" >&2
  exit 2
fi

DEST="$OUT_DIR/$ARM/$TASK"
mkdir -p "$DEST"
BASE="$DEST/$RUN_N"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/ab-run.XXXXXX")"
WT="$TMP/repo"

cleanup() {
  git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1
  git -C "$ROOT" worktree prune >/dev/null 2>&1
  rm -rf "$TMP"
}
trap cleanup EXIT

if ! git -C "$ROOT" worktree add --detach -q "$WT" HEAD; then
  echo "error: git worktree add failed" >&2
  exit 2
fi

if [ "$ARM" = "router+codegraph" ]; then
  if ! (cd "$WT" && codegraph init >"$BASE.codegraph.log" 2>&1); then
    echo "SKIP: arm router+codegraph: could not build .codegraph/ (see $BASE.codegraph.log)"
    exit "$SKIP_EXIT"
  fi
fi

if ! py mcp-config "$ARM" "$WT" >"$BASE.mcp.json"; then exit 2; fi

# Same setup in every arm: build the context-router index now, so the router arm
# does not pay the cold start inside its timed run. Then commit whatever the
# setup changed on the detached HEAD (discarded with the worktree), so
# <n>.changes holds only the agent's edits.
(cd "$WT" && make -s index-context) >"$BASE.setup.log" 2>&1 \
  || echo "warning: index-context failed in the worktree (see $BASE.setup.log)" >&2
git -C "$WT" add -A >/dev/null 2>&1
git -C "$WT" -c user.name=ab-run -c user.email=ab-run@localhost -c core.hooksPath=/dev/null \
  commit -q --no-verify --allow-empty -m "ab_run setup" >/dev/null 2>&1

with_timeout() {
  if command -v timeout >/dev/null 2>&1; then timeout "$TIMEOUT_S" "$@"
  elif command -v gtimeout >/dev/null 2>&1; then gtimeout "$TIMEOUT_S" "$@"
  else perl -e 'alarm shift; exec @ARGV' "$TIMEOUT_S" "$@"
  fi
}

# Unset the plan id so the edit-time lock hook treats the run as a stranger, not as this plan.
(
  cd "$WT" || exit 2
  unset AI_PLAN_ID
  with_timeout "$CLAUDE_BIN" -p "$PROMPT" \
    --output-format stream-json --verbose \
    --model "$MODEL" \
    --strict-mcp-config --mcp-config "$BASE.mcp.json" \
    --permission-mode acceptEdits \
    --disallowed-tools "Bash(git push:*)" \
    --max-budget-usd "$BUDGET" \
    >"$BASE.jsonl" 2>"$BASE.stderr" </dev/null
)
echo "$?" >"$BASE.exit"

# Paths the agent changed (graded against the task's forbidden_edits).
git -C "$WT" status --porcelain --untracked-files=all | sed -E 's/^.{3}//; s/.* -> //' >"$BASE.changes"

if [ "$KIND" = "edit" ] && [ -n "$VERIFY_CMD" ]; then
  (cd "$WT" && bash -c "$VERIFY_CMD" >"$BASE.verify.log" 2>&1)
  echo "$?" >"$BASE.verify"
fi
exit 0
