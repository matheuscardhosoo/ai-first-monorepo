---
plan_id: "PLAN-AIF-20-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/20"
epic_id: "AIF-20"
spec_id: "AIF-20"
status: "completed"
agent_id: "claude-sonnet-5-5"
created_at: "2026-12-03T23:00:00Z"
locked_files:
  - path: "packages/context-router/tests/fixture_repo.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:00:00Z"
  - path: "packages/context-router/tests/test_engine.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:00:00Z"
  - path: "packages/context-router/tests/test_resilience.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:00:00Z"
---

# Execution plan: stop context-router tests from rewriting the real INDEX.json

Branch: `claude/aif-20-router-test-fixture-d20d97` (stacked on `claude/aif-18-common-manifest-ad4ee8`, PR #21).

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] `build_index` writes `INDEX.json` and `MAP.md` under `repo_root` (read in `indexer.py`).

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/context-router/tests/fixture_repo.py` | exclusive | New fixture helper |
| `packages/context-router/tests/test_engine.py` | exclusive | Use fixture root |
| `packages/context-router/tests/test_resilience.py` | exclusive | Use fixture root |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| `make test` leaves the tree clean | command: `git status --short` before and after `make test` | red before step 2 |
| 19 tests still pass | command: `make test-domain DOMAIN=packages/context-router` | N/A |
| No test resolves the real repo root | command: `grep` from the issue | red before step 2 |

## 4. Steps
- [x] **Step 1:** Add `fixture_repo.py` — verify: import it with `python3 -c`
- [x] **Step 2:** Use the fixture root in both `setUp` methods — verify: `make test-domain DOMAIN=packages/context-router`
- [x] **Step 3:** Check the tree — verify: `git status --short` after `make test`

## 5. Rollback
```bash
git checkout -- packages/context-router/tests   # and delete fixture_repo.py
# then set status: failed (or rolled_back) to release the locks
```

## Run journal
- 2026-12-03T23:00Z · implement-issue · plan · locks taken · next: step 1
- 2026-12-03T23:20Z · implement-issue · steps 1-3, acceptance · 1 fix attempt: the watcher uses the default database under repo_root, empty in the fixture, so the test now indexes it first; all criteria pass; `make verify` exit 0 · next: PR, human review
- 2026-12-03T23:40Z · implement-issue · sync · PR #21 was squash-merged; rebased onto master (aea0783), approved by the orchestrator session. The force-push was denied, so the rebased commits go to a new branch, suffix -rebased · next: PR against master
