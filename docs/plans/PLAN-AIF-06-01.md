---
plan_id: "PLAN-AIF-06-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/6"
epic_id: "AIF-06"
spec_id: "AIF-06"
status: "completed"
agent_id: "claude-sonnet-5-5"
created_at: "2026-12-04T09:00:00Z"
locked_files:
  - path: "docs/plans/PLAN-AIF-06-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T09:00:00Z"
  - path: ".ai/mcp/servers.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T09:00:00Z"
  - path: ".ai/scripts/sync-mcp-configs.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T09:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T09:00:00Z"
  - path: "AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T09:00:00Z"
  - path: ".mcp.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T09:00:00Z"
  - path: ".cursor/mcp.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T09:00:00Z"
  - path: ".gemini/settings.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T09:00:00Z"
  - path: "packages/common/tests/test_sync_mcp_configs.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T09:00:00Z"
---

# Execution plan: AIF-06 MCP config generator

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] Signatures verified (mcp_server.py is stdio JSON-RPC).

## 2. Locks
| File | Mode | Why |
|---|---|---|
| .ai/mcp/servers.json | exclusive | Add `default`, drop filesystem |
| .ai/scripts/sync-mcp-configs.py | exclusive | New generator |
| Makefile | exclusive | install-agents, check-mcp-configs, verify |
| AGENTS.md | exclusive | One command line (stay under 5000 bytes) |
| .mcp.json, .cursor/mcp.json, .gemini/settings.json | exclusive | Generated output |
| packages/common/tests/test_sync_mcp_configs.py | exclusive | Tests |

## 3. Test list
| Acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Default set | test_sync_mcp_configs :: test_default_set | no |
| AI_MCP_EXTRA=github | :: test_extra_env | no |
| Cursor env rewrite | :: test_cursor_env_rewrite | no |
| Gemini siblings kept | :: test_gemini_preserves_siblings | no |
| Idempotent | :: test_second_run_identical | no |
| --check detects edit | :: test_check_detects_hand_edit | no |
| Review 1: --check ignores AI_MCP_EXTRA | :: test_check_ignores_extra_env | no |
| Review 2: extras never touch tracked files | :: test_extra_env_prints_local_setup | no |
| Review 3: Codex block carries env | :: test_codex_block_has_env_table | no |
| Review 4: `${REPO_ROOT}` per client | :: test_repo_root_placeholder_per_client | no |
| Review 5: bad Gemini JSON fails cleanly | :: test_invalid_gemini_settings_fails_cleanly | no |
| Review 6: url-only server | :: test_url_server_without_command | no |

## 4. Steps
- [x] **Step 1:** Tests (red) — verify: `python3 -m unittest discover -s packages/common/tests`
- [x] **Step 2:** servers.json + script — verify: same
- [x] **Step 3:** Makefile, AGENTS.md, generated files — verify: `make verify`

- [x] **Step 4 (PR 28 review fixes):** red tests, then script, servers.json, regenerated files — verify: `make verify` minus lint

### Review fix decisions
- **Extras stay out of tracked files.** No client has a git-ignored, repo-local file that *defines* MCP servers. Claude Code keeps local-scope servers in `~/.claude.json`. `.claude/settings.local.json` only approves or rejects `.mcp.json` entries. Gemini CLI has only user (`~/.gemini/settings.json`) and workspace settings. Cursor has `~/.cursor/mcp.json`. So `AI_MCP_EXTRA` now prints setup for each client: a `claude mcp add --scope local` command, JSON for `~/.cursor/mcp.json` and `~/.gemini/settings.json`, and the Codex TOML. It writes nothing. Limitation: the Cursor and Gemini extras are user-global, not per-project.
- **Repo root.** `servers.json` writes `${REPO_ROOT}/` in path args. Claude Code and Gemini get a path relative to the repo root (Claude Code starts project servers in the project dir; Gemini only loads `.gemini/settings.json` from the workspace). Cursor gets `${workspaceFolder}/`. Codex gets an absolute path plus `cwd`. Limitation: `mcp_server.py` reads `INDEX.json` from `os.getcwd()`, so a client that starts it elsewhere still finds no index. Fixing that changes server behavior and is out of scope here (AIF-07).
- **Docs checked on 2026-12-04:** Claude Code (`code.claude.com/docs/en/mcp`, `/settings`) and Gemini CLI (`docs/tools/mcp-server.md`). Cursor (`${workspaceFolder}`, `${env:}`) and Codex (`env` table, `cwd`, `url`) could not be fetched; they follow the conventions the original generator already used.

## 5. Rollback
```bash
git stash
make clean
```

## Run journal
- 2026-12-04T09:00Z · implement-issue · plan · plan created · next: write failing tests
- 2026-12-04T09:30Z · implement-issue · done · all criteria pass; make lint fails pre-existing (ruff, 140 errors on base) · next: PR
- 2026-12-04T13:00Z · implement-issue · plan · PR 28 review: 6 findings · next: failing tests
- 2026-12-04T13:45Z · implement-issue · done · 6 review findings fixed; 11 sync tests pass; gates minus lint pass · next: push to PR 28
