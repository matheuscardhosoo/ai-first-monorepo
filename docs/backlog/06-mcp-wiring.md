## Goal
Opening the repo in Claude Code, Cursor or Gemini CLI automatically connects the `context-router` MCP server, with configs generated from the single `.ai/mcp/servers.json`. Only servers that earn their per-session token cost are on by default.

## Why (evidence)
- `.ai/mcp/servers.json` is not a path any agent reads. Claude Code reads project servers from `.mcp.json` at the repo root; Cursor from `.cursor/mcp.json`; Gemini CLI from `.gemini/settings.json` (`mcpServers` key). So today `search_context` — the tool the whole retrieval strategy relies on — is never available unless someone wires it by hand.
- Every connected server adds its tool definitions to every session's context. Of the five servers, `filesystem` duplicates the agents' built-in file tools, and `postgres`/`sentry`/`github` need credentials most sessions don't have (a failing server is noise, and an error-returning tool teaches the agent to stop using tools — codegraph: "one or two `isError` responses early in a session and the agent stops calling codegraph entirely").
- Codegraph solves the same problem with an installer: one `AgentTarget` per agent in `src/installer/targets/`, each writing its own config shape, edits that preserve user keys, idempotent re-runs, and contract tests ("install idempotency, sibling preservation, uninstall reverses install"). This issue is a small, Python-only version of that idea.

## Context to load
- `.ai/mcp/servers.json`, `.gitignore`, `Makefile` (target list), `packages/context-router/context_router/mcp_server.py` (lines 1–30 and `main`)

## Scope
1. Restructure `.ai/mcp/servers.json`: keep the `mcpServers` map and add to each entry `"default": true|false`. Defaults: `context-router` → `true`; `github`, `postgres-local`, `sentry` → `false`; **remove** `filesystem`. For `context-router` use `"command": "python3", "args": ["packages/context-router/context_router/mcp_server.py"]` (already works from the repo root).
2. Create `.ai/scripts/sync-mcp-configs.py` (stdlib only):
   - Reads `servers.json`; builds the enabled set = entries with `default: true` plus any names in env `AI_MCP_EXTRA` (comma-separated).
   - Writes `.mcp.json` (Claude Code) and `.cursor/mcp.json` (Cursor) as `{"mcpServers": {...}}` with only `command`, `args`, `env` keys. For Cursor, rewrite `${VAR}` to `${env:VAR}`.
   - Merges into `.gemini/settings.json`: only the `mcpServers` key is replaced; any other keys already in that file are preserved.
   - Prints a ready-to-paste TOML block for Codex (`[mcp_servers.context-router]`, `command`, `args`) — Codex config is user-scoped, so don't write it.
   - `--check` mode: exit 1 (and name the file) if any generated file differs from what would be written. Output is deterministic (sorted keys, 2-space indent, trailing newline).
3. Makefile: `install-agents` target (`## Generate MCP configs for Claude Code, Cursor and Gemini from .ai/mcp/servers.json`) runs the script; `check-mcp-configs` runs it with `--check`; add `check-mcp-configs` to `verify`.
4. Commit the generated `.mcp.json`, `.cursor/mcp.json`, `.gemini/settings.json` (they contain no secrets — only `${VAR}` references).
5. Add `packages/common/tests/test_sync_mcp_configs.py` (`unittest`, temp dir via `--root`): default set; `AI_MCP_EXTRA=github`; Cursor env rewrite; Gemini sibling keys preserved; second run is byte-identical; `--check` detects a hand edit.
6. AGENTS.md "Commands": add `make install-agents` with one line: "after cloning, or after editing `.ai/mcp/servers.json`".

## Out of scope
- Adding CodeGraph's server (AIF-08 adds one entry to `servers.json` and re-runs the generator). Changing the MCP server's behavior (AIF-07).

## Acceptance criteria
- [ ] `make install-agents && git status --short` shows `.mcp.json`, `.cursor/mcp.json`, `.gemini/settings.json`.
- [ ] `python3 -c "import json;print(sorted(json.load(open('.mcp.json'))['mcpServers']))"` → `['context-router']`.
- [ ] `AI_MCP_EXTRA=github make install-agents && grep -c github .mcp.json` → ≥ 1; then `make install-agents` again restores the default.
- [ ] `printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"t","version":"0"}}}' '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | python3 packages/context-router/context_router/mcp_server.py | tail -n 1 | head -c 300` → a JSON line containing `"tools"`.
- [ ] `python3 -m unittest discover -s packages/common/tests 2>&1 | tail -n 5` → OK.
- [ ] `make verify` → 0.
- [ ] Manual (human): `claude mcp list` inside the repo shows `context-router` connected.

## Suggested model tier
mid (Sonnet-class). ~45 minutes.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-06-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-06-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-06: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
