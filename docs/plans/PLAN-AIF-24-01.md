---
plan_id: "PLAN-AIF-24-01"
issue: "#39"
epic_id: ""
spec_id: "SPEC-AIF-12"
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-24"
created_at: "2026-12-04T18:44:19Z"
last_checkpoint: "2026-12-04T18:51:07Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/scripts/lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:44:19Z"
  - path: ".ai/scripts/check-locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:44:19Z"
  - path: ".ai/templates/03-execution-plan.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:44:19Z"
  - path: "packages/common/tests/test_lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:44:19Z"
  - path: "packages/common/tests/test_check_locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:44:19Z"
  - path: "docs/plans/PLAN-AIF-24-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:44:19Z"
---

# Execution plan: AIF-24 directory locks, domain warnings and contract-file conflicts

Issue #39, SPEC-AIF-12 slice S4 (section 3, answer Q6 A).

## Scope
- [x] 1. `locked_files` paths ending in `/` are directory locks; the owner record stores `directory`; matching by whole segments (`lock_registry.py`).
- [x] 2. Domain warnings: two plans with different files under one `apps/<name>` or `packages/<name>` → warning, exit 0 (`lock_registry.py`, `check-locks.py`).
- [x] 3. Public-contract rule: `index.ts`, `api.go` or `__init__.py` at a domain root conflicts with any other plan in that domain (`lock_registry.py`).
- [x] 4. `check-locks` warns on `mode: shared-read`; template comment updated (`check-locks.py`, `03-execution-plan.md`).
- [x] 5. Tests (`test_lock_registry.py`, `test_check_locks.py`).

## Test list
- `packages/auth/` then `packages/auth/src/x.py` → conflict: `test_lock_registry.OverlapTest.test_directory_lock_blocks_file_below` and `test_check_locks.OverlapCheckTest.test_directory_covers_file`.
- `packages/auth/` then `packages/auth-client/x.py` → no conflict: `OverlapTest.test_directory_lock_matches_whole_segments`.
- Different files in `packages/x/` → warning, exit 0: `OverlapTest.test_same_domain_is_a_warning`, `OverlapCheckTest.test_same_domain_warns_and_passes`.
- `packages/x/__init__.py` vs `packages/x/src/y.py` → conflict: `OverlapTest.test_public_contract_blocks_domain`, `OverlapCheckTest.test_public_contract_conflicts`.
- `mode: shared-read` → warning line, exit 0: `OverlapCheckTest.test_shared_read_warns`.
- `make verify` → exit 0.

## Run journal
- 2026-12-04T18:51:07Z · implement-issue · AIF-24 · red tests in e1dc4a0 (15 failing), green in e629d56; 85 lock tests pass; mutants (segment match, contract rule, domain warning, shared-read warning) each turn tests red; `make verify` passes · locks released · next: AIF-25
