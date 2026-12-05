---
plan_id: "PLAN-AIF-PR55-FIX-02"
issue: "PR #55 re-review"
epic_id: ""
spec_id: "SPEC-AIF-12"
status: "in_progress"
agent_id: "claude-opus-5-5-pr55-fix-02"
created_at: "2026-12-05T03:00:00Z"
last_checkpoint: "2026-12-05T03:00:00Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/scripts/lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: ".ai/scripts/check-locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: ".ai/scripts/lock-adopt.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: ".ai/scripts/agent-start.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: ".ai/scripts/agent-finish.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: ".claude/hooks/before-edit.sh"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: "packages/common/tests/test_lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: "packages/common/tests/test_check_locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: "packages/common/tests/test_agent_worktree.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: "packages/common/tests/test_before_edit_hook.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: "packages/agent-evals/AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: "INDEX.json"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: "MAP.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: "docs/plans/PLAN-AIF-13-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
  - path: "docs/plans/PLAN-AIF-PR55-FIX-02.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T03:00:00Z"
---

# Execution plan: fix the PR 55 re-review findings (round 2)

Traces to PR #55 (SPEC-AIF-12 S2–S6, AIF-08, AIF-13). Round 1 was PLAN-AIF-PR55-FIX-01.

## 1. Pre-flight
- [x] Work is the PR 55 re-review, requested by the human in session.
- [ ] `make check-locks` passes.

## 2. Findings
| # | Finding | Fix |
|---|---|---|
| R1 | `agent-finish.py:118` squash-merged plan still in_progress on master holds locks for check-locks | agent-finish pushes a done marker `refs/ai-done/<plan>`; check-locks and lock-adopt treat a marked plan as finished |
| R2 | `agent-start.py:199` same branch for every run of an issue | branch takes the plan number suffix from the second run on |
| R3 | `lock-adopt.py:116` skips live plans committed on master | read master again; skip only plans with a done marker |
| R4 | `lock_registry.py:625` session AI_PLAN_ID wins over the worktree's plan-id file | plan-id file first, env fallback |
| R5 | `before-edit.sh:64` loads lock_registry from the project folder | load it from the edited worktree, fall back to HOOK_REPO |
| R6 | `check-locks.py:299` extra uncached ls-remote | lease_now with the default TTL |
| R7 | `lock_registry.py:217` src/index.ts and src/api.go not contracts | add them |
| D1 | AIF-08 `.mcp.json` check conflicts with AIF-06 | keep AIF-06; prove the printed `claude mcp add --scope local codegraph` command |
| D2 | AIF-13 step 5 block | add to `packages/agent-evals/AGENTS.md`; eval-gate must pass without changing the golden |

## 3. Test list
(filled while working)

## Run journal
