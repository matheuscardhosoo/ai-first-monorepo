---
plan_id: "PLAN-AIF-26-01"
issue: "#41"
epic_id: ""
spec_id: "SPEC-AIF-12"
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-26"
created_at: "2026-12-04T19:03:13Z"
last_checkpoint: "2026-12-04T19:07:49Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/scripts/lock-adopt.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:03:13Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:03:13Z"
  - path: "packages/common/tests/test_lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:03:13Z"
  - path: "docs/plans/PLAN-AIF-26-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:03:13Z"
---

# Execution plan: AIF-26 adopt in-progress plans into the lock registry

## 1. Pre-flight
- [x] Issue #41 has the `ready` label.
- [x] `make check-locks` passes.
- [x] Uses `lock_registry.read_registry`, `acquire`, `ref_for_key`, `lock_key` and `check-locks.py`'s `parse_frontmatter` (verified in the code).

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/lock-adopt.py` | exclusive | New script (scope 1) |
| `Makefile` | exclusive | `lock-adopt` target (scope 1) |
| `packages/common/tests/test_lock_registry.py` | exclusive | Tests (scope 2) |
| `docs/plans/PLAN-AIF-26-01.md` | exclusive | This plan |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| 2 in-progress plans on 2 branches → refs created; 2nd run creates none | test_lock_registry.py :: LockAdoptTest.test_adopts_plans_on_two_branches_once | yes |
| After adoption, check-locks prints no drift | test_lock_registry.py :: LockAdoptTest.test_no_drift_after_adoption | yes |
| Completed plans are ignored | test_lock_registry.py :: LockAdoptTest.test_ignores_plans_not_in_progress | yes |
| A path another plan holds is reported, not stolen (even when expired) | test_lock_registry.py :: LockAdoptTest.test_reports_conflict_and_does_not_steal | yes |
| Dry run changes nothing | test_lock_registry.py :: LockAdoptTest.test_dry_run_pushes_nothing | yes |
| `make verify` → exit 0 | `make verify` | n/a |

## 4. Steps
- [x] **Step 1:** `make lock-adopt` (`.ai/scripts/lock-adopt.py`, `Makefile`) — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 2:** Tests in `packages/common/tests/test_lock_registry.py` — verify: `make test-domain DOMAIN=packages/common`

## 5. Rollback
```bash
git checkout -- .ai/scripts/lock-adopt.py Makefile packages/common/tests/test_lock_registry.py
```

## Run journal
- 2026-12-04T19:03:13Z · implement-issue · PLAN-AIF-26-01 · plan written, locks requested
- 2026-12-04T19:07:49Z · implement-issue · PLAN-AIF-26-01 · tests red then green (7), 4 mutations each turn tests red; real origin dry run: 0 plans to adopt; make verify passes · locks released
