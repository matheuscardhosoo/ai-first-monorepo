---
plan_id: "PLAN-ISSUE-33-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/33"
epic_id: "ISSUE-33"
spec_id: "ISSUE-33"
status: "completed"
agent_id: "claude-opus-5-5"
created_at: "2026-12-04T13:00:00Z"
locked_files:
  - path: "packages/context-router/context_router/engine.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/context-router/tests/test_engine.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/context-router/tests/fixture_repo.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/agent-evals/agent_evals/datasets.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
---

# Execution plan: Build root governance from AGENTS.md and cover SDLC routing

## 1. Pre-flight
- [x] Issue #33 has the `ready` label.
- [x] `make check-locks` passes.
- [x] Signatures verified: `ContextSearchEngine._get_root_governance()`, `create_fixture_repo()`, `BenchmarkItem`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| packages/context-router/context_router/engine.py | exclusive | Parse `## Hard rules`; drop the hard-coded list |
| packages/context-router/tests/test_engine.py | exclusive | 2 new parser tests |
| packages/context-router/tests/fixture_repo.py | exclusive | Not in "Context to load". The fixture root still uses the removed `## 1. Core Architecture` heading, so `test_resilience.py` would see 0 invariants. Move it to `## Hard rules`, same rule text. |
| packages/agent-evals/agent_evals/datasets.py | exclusive | Add INTENT-009 |

## 3. Test list
| Acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Invariants equal the `## Hard rules` items | test_engine.py :: test_root_governance_reads_hard_rules | red before step 2 |
| No `## Hard rules` → empty invariants | test_engine.py :: test_root_governance_without_hard_rules | red before step 2 |
| Header still printed, existing behavior kept | test_resilience.py :: test_always_on_root_governance (unchanged) | n/a |
| SDLC question routes to root | INTENT-009 via `make eval-gate` | n/a |
| Other criteria | shell commands in the PR body | n/a |

## 4. Steps
- [x] **Step 1:** Write the 2 failing tests — verify: `make test-domain DOMAIN=packages/context-router 2>&1 | tail -n 15`
- [x] **Step 2:** Parse `## Hard rules` in `_get_root_governance()`; delete the hard-coded list; title and summary from root; move the fixture root to `## Hard rules` — verify: same
- [x] **Step 3:** Empty invariants print only the header line — verify: same
- [x] **Step 4:** Add INTENT-009 — verify: `make eval-gate; echo $?`
- [x] **Step 5:** If INTENT-009 does not route to root: stop and comment on #33. Do not edit root `AGENTS.md`.

## 5. Rollback
```bash
git checkout -- <locked paths>
make clean
# then set status: failed to release the locks
```

## Run journal
- 2026-12-04T13:00:00Z · implement-issue · plan · plan written, fixture_repo.py added to locks (reason above) · next: step 1
- 2026-12-04T13:40:00Z · implement-issue · done · 2 tests red then green; parser reads `## Hard rules`; INTENT-009 routes to root (eval 9/9); 0 fix attempts · next: PR
