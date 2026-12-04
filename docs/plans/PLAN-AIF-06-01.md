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

## 4. Steps
- [x] **Step 1:** Tests (red) — verify: `python3 -m unittest discover -s packages/common/tests`
- [x] **Step 2:** servers.json + script — verify: same
- [x] **Step 3:** Makefile, AGENTS.md, generated files — verify: `make verify`

## 5. Rollback
```bash
git stash
make clean
```

## Run journal
- 2026-12-04T09:00Z · implement-issue · plan · plan created · next: write failing tests
- 2026-12-04T09:30Z · implement-issue · done · all criteria pass; make lint fails pre-existing (ruff, 140 errors on base) · next: PR
