---
plan_id: "PLAN-AIF-22-01"
issue: "#37"
epic_id: ""
spec_id: "SPEC-AIF-12"
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-22"
created_at: "2026-12-04T18:30:29Z"
last_checkpoint: "2026-12-04T18:40:00Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/scripts/lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:30:29Z"
  - path: ".ai/scripts/locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:30:29Z"
  - path: ".ai/scripts/unlock.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:30:29Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:30:29Z"
  - path: "packages/common/tests/test_lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:30:29Z"
  - path: "docs/plans/PLAN-AIF-22-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:30:29Z"
---

# Execution plan: lock lease, heartbeat, make locks and make unlock (AIF-22)

Issue #37 (`ready`), SPEC-AIF-12 slice S2, sections 4 and 5 (F1, F4, F8). Q2 answer (A): 4 h lease with heartbeat.

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] `lock_registry.py` API read (AIF-21): `acquire`, `release`, `read_registry`, `_atomic_push` with `--force-with-lease`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/lock_registry.py` | exclusive | clock, registry time, heartbeat, steal, CLI entry for heartbeat |
| `.ai/scripts/locks.py` | exclusive | new: `make locks` table |
| `.ai/scripts/unlock.py` | exclusive | new: `make unlock` |
| `Makefile` | exclusive | `agent-heartbeat`, `locks`, `unlock`; heartbeat from `lint`, `test`, `verify` |
| `packages/common/tests/test_lock_registry.py` | exclusive | tests |
| `docs/plans/PLAN-AIF-22-01.md` | exclusive | this plan |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Steal at `lease_until` + 11 min succeeds, stores previous owner | `test_lock_registry.py :: LeaseTest.test_steal_after_grace_succeeds` | yes |
| Steal at `lease_until` - 1 min refused | `LeaseTest.test_steal_before_lease_end_refused` | yes |
| Steal inside the 10 min grace refused | `LeaseTest.test_steal_inside_grace_refused` | yes |
| Steal loses compare-and-swap to a concurrent heartbeat | `LeaseTest.test_steal_loses_cas_to_heartbeat` | — |
| Heartbeat moves `lease_until` for every path of the plan, not others | `LeaseTest.test_heartbeat_renews_every_path_of_plan` | yes |
| Heartbeat CLI soft mode never fails a gate | `LeaseCliTest.test_soft_heartbeat_unreachable_exits_zero` | — |
| Registry time comes from the server `Date` header (F8) | `RegistryTimeTest.*` | — |
| `make unlock` live lock without FORCE → non-zero, lock kept | `LeaseCliTest.test_unlock_live_without_force_refused` | yes |
| `make unlock` FORCE + typed confirmation deletes | `LeaseCliTest.test_unlock_force_with_confirmation_deletes` | — |
| `make unlock` expired lock deletes without FORCE | `LeaseCliTest.test_unlock_expired_without_force_deletes` | — |
| `make locks` with 1 lock → 1 row, state `live` | `LeaseCliTest.test_locks_one_live_row` | yes |
| `make locks` states expiring / expired / orphan | `StateTest.*` | — |

## 4. Steps
- [x] **Step 1:** clock parameter (`clock=` on acquire / heartbeat / states) — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 2:** `make agent-heartbeat PLAN=<id>`, compare-and-swap; called from `lint`, `test`, `verify` when `AI_PLAN_ID` is set
- [x] **Step 3:** steal after `lease_until` + 10 min with compare-and-swap; record previous owner; registry time, not local clock (F8)
- [x] **Step 4:** `make locks` table (`.ai/scripts/locks.py`)
- [x] **Step 5:** `make unlock PLAN=<id>` (`.ai/scripts/unlock.py`)
- [x] **Step 6:** tests

## 5. Rollback
```bash
git checkout -- .ai/scripts/lock_registry.py Makefile packages/common/tests/test_lock_registry.py
rm -f .ai/scripts/locks.py .ai/scripts/unlock.py
make lock-release PLAN=PLAN-AIF-22-01
```

## Checkpoint
- Last finished step: Step 6 (all steps done)
- Next step: none
- Open failure and hypothesis: —
- Open questions (posted on the issue): —

## Review rounds
| Round | MRS | Verdict | Findings (id: status) |
|---|---|---|---|

## Run journal
- 2026-12-04T18:30Z · implement-issue · plan · plan and locks written · next: check-locks, lock-acquire, red tests
- 2026-12-04T18:32Z · implement-issue · red · 24 new tests fail (d97ea2f) · next: registry code
- 2026-12-04T18:38Z · implement-issue · green · clock, registry time (server Date header, else local), heartbeat, steal, locks.py, unlock.py, Makefile (3bab926); 6 mutations each turn a test red · next: verify
- 2026-12-04T18:40Z · implement-issue · done · make verify passes; `make locks` and `AI_PLAN_ID=… make lint` tried on the real origin · next: lock-release
