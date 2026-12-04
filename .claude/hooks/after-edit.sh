#!/usr/bin/env bash
# Claude Code PostToolUse hook (matcher: Edit|Write|MultiEdit). Soft and non-blocking.
#   1. An edited AGENTS.md refreshes INDEX.json and MAP.md in the background.
#   2. A file under apps/ or packages/ that no in_progress plan locks gets a reminder.
# Do NOT add a hook that denies Read, Grep or Bash. A deny hook was A/B-tested
# (docs/design/agent-codegraph-adoption.md) and rejected: the agent fought the deny and
# routed around it. Use hooks for freshness and soft context only.
# Any internal error exits 0: a broken hook must not break the session.

ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." 2>/dev/null && pwd)}"
HOOK_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." 2>/dev/null && pwd)"
INPUT="$(cat 2>/dev/null)" || INPUT=""

RESULT="$(HOOK_INPUT="$INPUT" HOOK_ROOT="$ROOT" HOOK_REPO="$HOOK_REPO" python3 -I - <<'PY' 2>/dev/null
import glob
import importlib.util
import json
import os
import sys

try:
    data = json.loads(os.environ.get("HOOK_INPUT", ""))
    path = data["tool_input"]["file_path"]
    if not isinstance(path, str) or not path:
        sys.exit(0)
    root = os.path.realpath(os.environ["HOOK_ROOT"])
    full = path if os.path.isabs(path) else os.path.join(root, path)
    rel = os.path.relpath(os.path.realpath(full), root).replace(os.sep, "/")
    if rel.startswith("../"):
        sys.exit(0)
    if os.path.basename(rel) == "AGENTS.md":
        print("INDEX")
    if rel.startswith(("apps/", "packages/")):
        script = os.path.join(os.environ["HOOK_REPO"], ".ai", "scripts", "check-locks.py")
        sys.path.insert(0, os.path.join(os.environ["HOOK_REPO"], "packages", "common"))
        spec = importlib.util.spec_from_file_location("check_locks", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        locked = set()
        for plan in glob.glob(os.path.join(root, "docs", "plans", "PLAN-*.md")):
            try:
                with open(plan, encoding="utf-8") as handle:
                    front = module.parse_frontmatter(handle.read())
            except (OSError, UnicodeDecodeError, ValueError):
                continue
            if front.get("status") != "in_progress":
                continue
            items = front.get("locked_files", [])
            for item in items if isinstance(items, list) else []:
                value = item.get("path") if isinstance(item, dict) else item
                if isinstance(value, str):
                    locked.add(value.strip().lstrip("./"))
        if rel not in locked:
            message = (
                f"{rel} is not in any in_progress plan's locked_files. "
                "Add it to your plan and run `make check-locks`."
            )
            print("CTX" + json.dumps({"hookSpecificOutput": {
                "hookEventName": "PostToolUse", "additionalContext": message}}))
except Exception:
    pass
PY
)" || RESULT=""

# One refresh at a time: a lock directory under the git-ignored .ai/cache/.
# A lock older than 2 minutes is stale (a killed run) and is removed.
refresh_index() {
  cd "$ROOT" 2>/dev/null || return 0
  local lock=".ai/cache/index-context.lock"
  mkdir -p .ai/cache 2>/dev/null || return 0
  if [ -d "$lock" ] && [ -n "$(find "$lock" -maxdepth 0 -mmin +2 2>/dev/null)" ]; then
    rmdir "$lock" 2>/dev/null
  fi
  mkdir "$lock" 2>/dev/null || return 0
  make -s index-context >/dev/null 2>&1
  rmdir "$lock" 2>/dev/null
  return 0
}

while IFS= read -r line; do
  case "$line" in
    INDEX)
      ( trap '' HUP; refresh_index </dev/null >/dev/null 2>&1 & ) >/dev/null 2>&1
      ;;
    CTX*)
      printf '%s\n' "${line#CTX}"
      ;;
  esac
done <<< "$RESULT"
exit 0
