---
plan_id: "PLAN-AIF-08-01"
issue: "#8"
epic_id: ""
spec_id: ""
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-08"
created_at: "2026-12-04T19:14:39Z"
last_checkpoint: "2026-12-04T19:18:46Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: "docs/plans/PLAN-AIF-08-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:14:39Z"
  - path: "docs/adr/0004-adopt-codegraph-for-code-intelligence.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:14:39Z"
  - path: ".ai/mcp/servers.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:14:39Z"
  - path: ".gitignore"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:14:39Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:14:39Z"
  - path: "docs/code-intelligence.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:14:39Z"
  - path: "AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:14:39Z"
  - path: "packages/common/tests/test_code_intelligence.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:14:39Z"
---

# Execution plan: Adopt CodeGraph as the optional code-intelligence layer

## 1. Pre-flight
- [x] Issue #8 has the `ready` label.
- [x] `make check-locks` passes.
- [x] `codegraph` is not on PATH on this machine; targets must SKIP cleanly. Tests stub the CLI. No global install (batch rule).

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `docs/adr/0004-adopt-codegraph-for-code-intelligence.md` | exclusive | Scope 1 (0003 is taken by AIF-28) |
| `.ai/mcp/servers.json` | exclusive | Scope 2 |
| `.gitignore` | exclusive | Scope 2 |
| `Makefile` | exclusive | Scope 4 |
| `docs/code-intelligence.md` | exclusive | Scope 5 |
| `AGENTS.md` | exclusive | Scope 6 |
| `packages/common/tests/test_code_intelligence.py` | exclusive | Tests for scope 2, 4 |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| No codegraph: code-index, affected, cycles print SKIP, exit 0 | test_code_intelligence.py :: test_targets_skip_without_codegraph | |
| test-affected skips without codegraph | test_code_intelligence.py :: test_test_affected_skips_without_codegraph | |
| code-index runs `init` without `.codegraph/`, `sync` with it | test_code_intelligence.py :: test_code_index_init_then_sync | yes |
| affected pipes the branch diff to `codegraph affected --stdin --quiet` | test_code_intelligence.py :: test_affected_pipes_diff | |
| test-affected runs pytest on affected Python test files; skips on empty list | test_code_intelligence.py :: test_test_affected_runs_listed_tests, test_test_affected_empty_list | yes |
| cycles propagates codegraph's exit code; verify depends on cycles | test_code_intelligence.py :: test_cycles_exit_code, test_verify_runs_cycles | yes |
| servers.json entry is opt-in with --no-telemetry | test_code_intelligence.py :: test_servers_json_codegraph_entry | |
| `.codegraph` is git-ignored | test_code_intelligence.py :: test_codegraph_dir_ignored | |
| ADR exists, budget passes | `ls docs/adr/*-adopt-codegraph*`, `make check-context-budget` | n/a |

## 4. Steps
- [x] **Step 1:** ADR 0004 — verify: `ls docs/adr/*-adopt-codegraph-for-code-intelligence.md`
- [x] **Step 2:** servers.json entry + `.codegraph/` in .gitignore — verify: `git check-ignore .codegraph`, `make check-mcp-configs`
- [x] **Step 3:** Do NOT run `codegraph install` (nothing to do; documented in ADR).
- [x] **Step 4:** Makefile targets code-index, affected, test-affected, cycles; cycles in verify — verify: tests
- [x] **Step 5:** docs/code-intelligence.md (<= 60 lines)
- [x] **Step 6:** AGENTS.md Navigation block — verify: `make check-context-budget`

## 5. Rollback
```bash
git checkout -- <locked paths>
```

## Run journal
- 2026-12-04T19:18:46Z · implement-issue · AIF-08 · 11 tests (red at 0cee831, green at 33b7360). 4 mutations (init-always, cycles out of verify, cycles `|| true`, pytest `|| true`) each turn 1 test red.
- Acceptance: AC1 3 SKIP + exit 0; AC5 `.codegraph`; AC6 1 ADR + check-context-budget PASS; `make verify` PASS.
- AC2/AC3 not runnable: codegraph is not installed here and the batch forbids global installs. A human runs `make code-index`, then the AC2/AC3 commands.
- AC4 deviates: `AI_MCP_EXTRA=codegraph make install-agents` prints a `claude mcp add --scope local` command; `.mcp.json` keeps the default set (AIF-06 design, enforced by `check-mcp-configs`), so the grep prints 0, not 1. Generator unchanged (out of scope).
- `.gitignore` uses `.codegraph` (no trailing slash) so `git check-ignore .codegraph` matches before the directory exists.
