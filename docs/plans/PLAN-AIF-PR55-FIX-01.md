---
plan_id: "PLAN-AIF-PR55-FIX-01"
issue: "PR #55 review"
epic_id: ""
spec_id: "SPEC-AIF-12"
status: "in_progress"
agent_id: "claude-opus-5-5-pr55-fix"
created_at: "2026-12-04T21:00:00Z"
last_checkpoint: "2026-12-04T21:00:00Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".claude/hooks/before-edit.sh"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: ".ai/scripts/lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: ".ai/scripts/check-locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: ".ai/scripts/agent-start.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: ".ai/scripts/agent-finish.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: ".ai/scripts/lock-adopt.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: "packages/common/tests/test_before_edit_hook.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: "packages/common/tests/test_lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: "packages/common/tests/test_check_locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: "packages/common/tests/test_agent_worktree.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: "packages/common/tests/test_code_intelligence.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: "docs/code-intelligence.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
  - path: "docs/plans/PLAN-AIF-PR55-FIX-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T21:00:00Z"
---

# Execution plan: fix the 8 PR 55 code-review findings

Traces to: PR #55 code review (session "Code review of PR 55"), issues #37–#41 and #8 (SPEC-AIF-12, AIF-08).

## 1. Pre-flight
- [x] Findings come from the PR 55 review; each maps to an approved `ready` issue already in this PR.
- [ ] `make check-locks` passes; `make lock-acquire PLAN=PLAN-AIF-PR55-FIX-01`.

## 2. Steps (one red-then-green test per finding)
- [ ] **F1 (blocker):** the edit hook resolves the repo from the edited file's worktree, and `agent-start` writes `.ai/cache/plan-id`. Files: `.claude/hooks/before-edit.sh`, `.ai/scripts/agent-start.py`.
- [ ] **F2 (blocker):** `is_contract` also covers a Python package's `__init__.py` one level below the domain root (`packages/<d>/<pkg>/__init__.py`, `packages/<d>/src/<pkg>/__init__.py`). File: `.ai/scripts/lock_registry.py`.
- [ ] **F3 (blocker):** `agent-start` picks the next free `PLAN-<id>-NN` instead of always `-01`. File: `.ai/scripts/agent-start.py`.
- [ ] **F4 (blocker):** `check-locks` skips registry locks past lease + grace (warns instead), like `lock-acquire`. File: `.ai/scripts/check-locks.py`.
- [ ] **F5 (blocker):** after a squash merge, a stale `in_progress` copy on `master` does not get re-locked: `lock-adopt` ignores the default branch and a terminal status on any branch wins; `agent-finish` warns when master's copy is stale. Files: `.ai/scripts/lock-adopt.py`, `.ai/scripts/agent-finish.py`.
- [ ] **F6 (minor):** `check-locks-diff` fails closed when the registry is unreachable in CI (`CI`/`GITHUB_ACTIONS` set); local runs keep the soft warning. File: `.ai/scripts/check-locks.py`.
- [ ] **F7 (minor):** `make cycles` skips when `.codegraph/` has no index. Files: `Makefile`, `docs/code-intelligence.md`.
- [ ] **F8 (minor):** one helper, `lock_registry.lease_now`, gives every lease check the registry's clock (cached with the registry). Files: `.ai/scripts/lock_registry.py`, `.ai/scripts/check-locks.py`.

## 3. Test list
| Finding | Test |
|---|---|
| F1 | `test_before_edit_hook.py` — edit in another worktree is blocked; `test_agent_worktree.py` — plan-id file written |
| F2 | `test_lock_registry.py` — nested package `__init__.py` is a contract |
| F3 | `test_agent_worktree.py` — existing `-01` plan on master gives `-02` |
| F4 | `test_check_locks.py` — expired directory lock does not fail `check-locks` |
| F5 | `test_lock_registry.py` — `lock-adopt` skips master copy and completed-elsewhere plans |
| F6 | `test_check_locks.py` — unreachable registry with `CI=true` is a violation |
| F7 | `test_code_intelligence.py` — `cycles` skips without `.codegraph/` |
| F8 | `test_lock_registry.py` — `conflicts_for` uses the registry clock, not the local one |

## 4. Run journal
