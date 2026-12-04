---
plan_id: "PLAN-AIF-11-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/11"
epic_id: "AIF-11"
spec_id: "AIF-11"
status: "completed"
agent_id: "claude-sonnet-5-5"
created_at: "2026-12-04T12:00:00Z"
locked_files:
  - path: "docs/plans/PLAN-AIF-11-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T12:00:00Z"
  - path: ".ai/scripts/pre-commit-hook.sh"
    mode: "exclusive"
    acquired_at: "2026-12-04T12:00:00Z"
  - path: ".githooks/pre-commit"
    mode: "exclusive"
    acquired_at: "2026-12-04T12:00:00Z"
  - path: ".claude/settings.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T12:00:00Z"
  - path: ".claude/hooks/after-edit.sh"
    mode: "exclusive"
    acquired_at: "2026-12-04T12:00:00Z"
  - path: "packages/common/tests/test_after_edit_hook.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T12:00:00Z"
  - path: "packages/common/tests/test_pre_commit_hook.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T14:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T12:00:00Z"
  - path: "AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T12:00:00Z"
  - path: "packages/agent-evals/README.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T12:00:00Z"
---

# Execution plan: Fix git pre-commit hook and add soft Claude Code hooks

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] Rebased onto master (#29 merged); issue text reconciled with current repo (see journal).

## 2. Locks
| File | Mode | Why |
|---|---|---|
| .githooks/pre-commit | exclusive | moved from .ai/scripts/pre-commit-hook.sh, made cheap |
| .claude/settings.json, .claude/hooks/after-edit.sh | exclusive | new soft hook |
| packages/common/tests/test_after_edit_hook.py | exclusive | hook test |
| Makefile, AGENTS.md | exclusive | install-hooks target and docs line |
| packages/agent-evals/README.md | exclusive | fix stale hook path |

## 3. Test list
| Acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| AGENTS.md edit exits 0, no reminder | test_after_edit_hook :: test_agents_md_edit | no |
| locked file: no reminder | test_after_edit_hook :: test_locked_file | no |
| unlocked file: reminder, exit 0 | test_after_edit_hook :: test_unlocked_file | no |
| malformed input exits 0 | test_after_edit_hook :: test_malformed_input | no |
| file outside apps/ and packages/: no reminder | test_after_edit_hook :: test_file_outside_domains | no |
| AGENTS.md edit refreshes the index | test_after_edit_hook :: test_agents_md_edit | yes |
| unlocked domain AGENTS.md: reminder and refresh | test_after_edit_hook :: test_unlocked_domain_agents_md | yes |
| one index refresh at a time | test_after_edit_hook :: test_index_refresh_skipped_while_locked | yes |
| install-hooks enables .githooks/pre-commit | test_pre_commit_hook :: test_install_hooks_points_at_executable_hook | yes |
| AGENTS.md with unstaged changes rejects the commit | test_pre_commit_hook :: test_partially_staged_agents_md_is_rejected | yes |
| install-hooks, commit timing, conflicting plans | manual commands in PR | n/a |

## 4. Steps
- [x] **Step 1:** Hook test (red) then after-edit.sh + settings.json (green)
- [x] **Step 2:** Move git hook to .githooks/pre-commit, make it cheap; update install-hooks
- [x] **Step 3:** AGENTS.md line, stale references
- [x] **Step 4:** Prove acceptance criteria and `make verify`

## 5. Rollback
```bash
git stash
make clean
```

## Run journal
- 2026-12-04T12:00Z · implement-issue · plan · Reconciliation: check-agent-docs and check-context-budget exist (hook runs them); AGENTS.md was rewritten (Commands block now has install-agents; add install-hooks, budget 5000 B); .claude/ exists but has no settings.json; docs/plans and tests use stdlib unittest · next: write failing test
- 2026-12-04T12:30Z · implement-issue · done · all acceptance criteria proven; hook timing 0.23 s without context file, 0.36 s with AGENTS.md; SPEC-002 historical path mention left untouched (not in scope) · next: PR
- 2026-12-04T14:00Z · implement-issue · review · PR 30 review: domain AGENTS.md reminder, index-refresh lock, partial-staging guard, install-hooks reproduction test · next: failing tests
- 2026-12-04T14:30Z · implement-issue · done · review fixes green (10 hook tests, red first; install-hooks test mutation-checked against the old hooksPath); hook 0.04 s · next: push
