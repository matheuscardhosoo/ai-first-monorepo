---
plan_id: "PLAN-AIF-29-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/45"
epic_id: "EPIC-003"
spec_id: "SPEC-003"
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-29"
created_at: "2026-12-04T18:00:00Z"
locked_files:
  - path: "packages/common/tests/test_nightly_queue.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:00:00Z"
  - path: ".ai/scripts/nightly-queue.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:00:00Z"
  - path: "docs/plans/PLAN-AIF-29-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:00:00Z"
---

# Execution plan: Move nightly queue rules into make nightly-queue

## 1. Pre-flight
- [x] Issue #45 has the `ready` label. Spec SPEC-003 slice S3 is `tech_approved`.
- [x] `make check-locks` passes.
- [x] Frontmatter parsing reuses `parse_frontmatter` from `.ai/scripts/check-locks.py`; `gh api` REST only (GITHUB.md).

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/common/tests/test_nightly_queue.py` | exclusive | Scope 1: tests with injected reads |
| `.ai/scripts/nightly-queue.py` | exclusive | Scope 2: the queue script |
| `Makefile` | exclusive | Scope 3: `nightly-queue` target (not in `verify`) |
| `docs/plans/PLAN-AIF-29-01.md` | exclusive | This plan |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Each state NEW/LIVE/STALLED/DONE/FAILED | `test_nightly_queue.py :: StateTest.*` | yes |
| `resume_count: 3` → needs-human | `StateTest.test_resume_count_three_needs_human` | yes |
| @B-003-12 open loop before NEW | `OrderTest.test_open_loop_ordered_before_new` | yes |
| Dependency order (#n, after #n, AIF-NN) | `OrderTest.test_dependency_*` | yes |
| @B-003-11 generated files only → both base master | `BaseTest.test_shared_generated_files_do_not_stack` | yes |
| Real shared file → stacked | `BaseTest.test_real_shared_file_stacks` | yes |
| Max stack depth 2 | `BaseTest.test_stack_depth_limited_to_two` | yes |
| Cap 6 | `OrderTest.test_cap_six` | yes |
| `make nightly-queue` → valid JSON with state + reason | command in Acceptance | n/a |

## 4. Steps
- [x] **Step 1:** Tests first in `packages/common/tests/test_nightly_queue.py` — verify: tests fail.
- [x] **Step 2:** `.ai/scripts/nightly-queue.py` — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 3:** `nightly-queue` Makefile target — verify: `make nightly-queue | python3 -m json.tool | head -20`

## 5. Rollback
```bash
git checkout -- Makefile && rm -f .ai/scripts/nightly-queue.py packages/common/tests/test_nightly_queue.py
# then set status: failed to release the locks
```

## Run journal
- 2026-12-04T18:00Z · implement-issue · plan · plan + locks written · next: tests first
- 2026-12-04T18:20Z · implement-issue · step 1 · 28 tests failed (script missing) · next: script
- 2026-12-04T18:40Z · implement-issue · step 2 · `nightly-queue.py` done, 31 tests pass; mutations (no generated-file filter; LOOP-OPEN ranked last) turn @B-003-11 and @B-003-12 red · next: Makefile
- 2026-12-04T18:50Z · implement-issue · step 3 · real run: 15 entries, all with state and reason; overlap reads only the issue `## Scope` (Context to load lists read-only files); "Depends on:" with a colon parsed · next: done
- 2026-12-04T18:55Z · implement-issue · finish · `make verify` passes; status completed; locks released
