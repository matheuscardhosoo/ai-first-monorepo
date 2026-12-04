---
plan_id: "PLAN-AIF-07-01"
issue: "#7"
epic_id: ""
spec_id: ""
status: "in_progress"
agent_id: "claude-opus-5-5-fork-aif-07"
created_at: "2026-12-04T19:09:11Z"
last_checkpoint: ""
resume_count: 0
fix_attempts: 0
locked_files:
  - path: "packages/context-router/context_router/engine.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/context-router/context_router/api.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/context-router/context_router/mcp_server.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/context-router/context_router/indexer.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/context-router/context_router/cli.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/context-router/AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/context-router/scripts/measure_payload.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/context-router/tests/test_engine.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/context-router/tests/test_mcp_server.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/context-router/tests/test_resilience.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/context-router/tests/test_indexer.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/context-router/tests/fixture_repo.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "apps/web/AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "apps/api-gateway/AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/auth/AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "packages/database/AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "INDEX.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "MAP.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
  - path: "docs/plans/PLAN-AIF-07-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:09:11Z"
---

# Execution plan: AIF-07 context-router response hygiene

## 1. Pre-flight
- [x] Issue #7 has the `ready` label.
- [ ] `make check-locks` passes.
- [x] Uses `parse_frontmatter`, `ContextSearchEngine.search`, `MCPServer.handle_request` (read in the code).

Notes on drift since the issue was written:
- `BENCHMARK_INTENTS` now has 33 intents (AIF-09), not 8. The payload measurement uses all of them.
- The four phantom domains still hold only `AGENTS.md` (`git ls-files`).
- Baseline is measured with `include_session=False`, so active plans on the branch do not skew it.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/context-router/context_router/{engine,api,cli,mcp_server,indexer}.py` | exclusive | Scope 1–6 |
| `packages/context-router/scripts/measure_payload.py` | exclusive | Scope 0 |
| `packages/context-router/tests/*` (listed) | exclusive | Scope 7 |
| `packages/context-router/AGENTS.md` | exclusive | Public contract gains `include_root_governance` |
| 4 phantom `AGENTS.md` | exclusive | Scope 2 `status: planned` |
| `INDEX.json`, `MAP.md` | exclusive | Scope 8 |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Governance absent by default, present with flag | test_engine :: test_root_governance_opt_in | |
| Planned domain note in results | test_engine :: test_planned_domain_note | |
| Output cap 6,000 chars + marker | test_engine :: test_context_cap | |
| Indexer stores `status`, MAP shows planned | test_indexer :: test_planned_status_in_index_and_map | |
| Default tools = 2; `CONTEXT_ROUTER_TOOLS=all` = 6 | test_mcp_server :: test_tools_list_default / _all | |
| `initialize` has `instructions` ≤ 700 chars | test_mcp_server :: test_initialize_instructions | |
| Unknown domain / empty intent / zero results → no `isError` | test_mcp_server :: test_*_success_shaped | |
| Real exception → `isError` + retry text | test_mcp_server :: test_exception_is_error | |
| Payload ≥ 20% lower | `python3 packages/context-router/scripts/measure_payload.py` | |

## 4. Steps
- [x] **Step 0:** baseline — `avg_payload_tokens=1049.4` over 33 intents.
- [ ] **Step 1:** root governance opt-in (engine, api, CLI `--with-root`).
- [ ] **Step 2:** `status: planned` (indexer, MAP, engine note, 4 domains).
- [ ] **Step 3:** tool surface (`CONTEXT_ROUTER_TOOLS=all`).
- [ ] **Step 4:** `SERVER_INSTRUCTIONS` in `initialize`.
- [ ] **Step 5:** success-shaped guidance in `tools/call`.
- [ ] **Step 6:** `MAX_CONTEXT_CHARS` cap.
- [ ] **Step 7:** tests (written first, per step).
- [ ] **Step 8:** `make index-context`; commit `INDEX.json` + `MAP.md`.

## 5. Rollback
```bash
git checkout -- packages/context-router apps/web/AGENTS.md apps/api-gateway/AGENTS.md packages/auth/AGENTS.md packages/database/AGENTS.md INDEX.json MAP.md
```

## Run journal
