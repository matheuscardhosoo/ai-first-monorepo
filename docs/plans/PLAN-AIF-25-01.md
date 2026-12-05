---
plan_id: "PLAN-AIF-25-01"
issue: "#40"
epic_id: ""
spec_id: "SPEC-AIF-12"
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-25"
created_at: "2026-12-04T18:52:44Z"
last_checkpoint: "2026-12-04T19:01:00Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/scripts/lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:52:44Z"
  - path: ".ai/scripts/check-locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:52:44Z"
  - path: ".claude/hooks/before-edit.sh"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:52:44Z"
  - path: ".claude/settings.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:52:44Z"
  - path: ".githooks/pre-commit"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:52:44Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:52:44Z"
  - path: "packages/common/tests/test_before_edit_hook.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:52:44Z"
  - path: "packages/common/tests/test_pre_commit_hook.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:52:44Z"
  - path: "packages/common/tests/test_lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:52:44Z"
  - path: "packages/common/tests/test_check_locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:52:44Z"
  - path: "docs/plans/PLAN-AIF-25-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:52:44Z"
---

# Execution plan: AIF-25 check locked paths at edit time, in pre-commit and in CI

Issue #40, SPEC-AIF-12 slice S5 (section 5, F6 and F10).

## Scope
- [x] 1. `conflicts_for(paths, own_plan)` returns other plans' locks covering the paths; `ls-remote` output cached max 60 s (`lock_registry.py`).
- [x] 2. `.claude/hooks/before-edit.sh` for `PreToolUse` on `Edit|Write|MultiEdit` under `apps/` or `packages/`: other plan → exit 2 with the holder; own → exit 0; unlocked → warn, exit 0; no plan id → warn, exit 0 (`before-edit.sh`, `settings.json`).
- [x] 3. `.githooks/pre-commit` warns on staged paths locked by another plan; never blocks.
- [x] 4. `make check-locks-diff BASE=origin/master` fails on a conflict in the branch diff; a `verify` dependency (`Makefile`, `check-locks.py`).
- [x] 5. Tests that feed hook JSON on stdin (`test_before_edit_hook.py`, `test_pre_commit_hook.py`).

## Test list
- `conflicts_for`: same path, directory cover, contract rule, own plan ignored, expired lock ignored, cache reused within 60 s and refreshed after: `test_lock_registry.ConflictsForTest`.
- Edit of a file locked by another plan → exit 2, stderr names the plan: `test_before_edit_hook.BeforeEditHookTest.test_other_plan_lock_denies`.
- Edit of an own-plan file → exit 0: `test_own_lock_allows`.
- No plan id → exit 0 and a warning: `test_no_plan_id_warns`.
- Unlocked path → warning, exit 0; path outside apps/packages → silent: `test_unlocked_path_warns`, `test_outside_domains_is_silent`.
- Pre-commit, staged path locked by another plan → warning, exit 0; a lock recorded for the current branch is own: `test_pre_commit_hook.PreCommitLockWarningTest`.
- `check-locks --diff BASE` → violation on conflict, pass on own plan's lock: `test_check_locks.DiffCheckTest`.
- `grep -c PreToolUse .claude/settings.json` → 1; `make verify` → exit 0.

## Run journal
- 2026-12-04T19:01:00Z · implement-issue · AIF-25 · red tests in b0229f7 (29 failing), green in e2dfedb. The first real commit showed the pre-commit warning flagging this branch's own locks (no AI_PLAN_ID); added a failing test, then counted locks recorded for the current branch as own. Mutants (expired-lock skip, cache TTL, hook exit 2) each turn tests red. `make check-locks-diff` passes on the batch branch with no plan edits needed; `make verify` passes · locks released · next: AIF-26
