---
plan_id: "PLAN-AIF-35-01"
issue: "#59"
epic_id: "" # optional: EPIC-[000]
spec_id: "" # optional: SPEC-[000]
status: "completed"
agent_id: "claude-opus-5-5-local-aif-35"
created_at: "2026-12-05T11:49:55Z"
last_checkpoint: "2026-12-05T12:01:30Z" # UTC ISO time of the last checkpoint; set after every commit (nightly-run)
resume_count: 0 # times a later run resumed this plan; max 3, then NEEDS-HUMAN
fix_attempts: 0 # fix attempts for the current failure; circuit breaker at 2
locked_files:
  - path: "CHANGELOG.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:49:55Z"
  - path: "INDEX.json"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:49:55Z"
  - path: "MAP.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:49:55Z"
  - path: "docs/plans/PLAN-AIF-35-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:49:55Z"
  - path: "packages/context-router/context_router/indexer.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:49:55Z"
  - path: "packages/context-router/tests/test_indexer.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:52:00Z"
  - path: "packages/context-router/context_router/cli.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T12:30:00Z"
  - path: ".ai/scripts/check-index.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T12:30:00Z"
---

# Execution plan: Do not rewrite INDEX.json when only generated_at would change

## 1. Pre-flight
- [x] Issue has the `ready` label (or epic `product_approved` + spec `tech_approved`).
- [x] `make check-locks` passes.
- [x] Dependencies and signatures I will use are verified in the code or manifest.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/context-router/context_router/indexer.py` | exclusive | `write_artifacts` skips writes when only `generated_at` changes |
| `packages/context-router/tests/test_indexer.py` | exclusive | reproduction tests |
| `CHANGELOG.md` | exclusive | one Unreleased line |
| `INDEX.json`, `MAP.md` | exclusive | added by agent-start; not expected to change |
| `docs/plans/PLAN-AIF-35-01.md` | exclusive | this plan |
| `packages/context-router/context_router/cli.py` | exclusive | review R2: print only the files written |
| `.ai/scripts/check-index.py` | exclusive | review R1: use the shared ignore rule |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Same scan twice → INDEX.json bytes and both mtimes unchanged | test_indexer.py :: test_write_artifacts_keeps_files_when_only_timestamp_changes | yes (fails on master) |
| Corrupt INDEX.json is rebuilt; return lists only written files | test_indexer.py :: test_write_artifacts_rebuilds_corrupt_index | yes (fails on 851f823) |
| Only `generated_at` is ignored, a missing key is a change | test_indexer.py :: test_index_unchanged_ignores_only_generated_at | yes (fails on 851f823) |
| Real AGENTS.md change → both files rewritten | test_indexer.py :: test_write_artifacts_rewrites_on_content_change | yes (fails if writes are always skipped) |

## 4. Steps
- [x] **Step 1:** Failing test first in `packages/context-router/tests/`: write artifacts, then write again with identical scanned files → `INDEX.json` bytes (including `generated_at`) and both mtimes are unchanged. A real content change still rewrites both files.
- [x] **Step 2:** `packages/context-router/context_router/indexer.py` → `write_artifacts`: if the existing `INDEX.json` equals the new data when `generated_at` is ignored, keep the old file and its `generated_at`. Write `MAP.md` only when its text changes.
- [x] **Step 3:** One line in `CHANGELOG.md` under `## [Unreleased]`.

## 5. Rollback
```bash
git stash            # or: git checkout -- <locked paths>
make clean
# then set status: failed (or rolled_back) to release the locks
```

## Checkpoint
<!-- Rewritten after every commit (nightly-run → Checkpoint protocol). A resumed run starts here. -->
- Last finished step: review findings R1–R5 applied
- Next step: none — human review and merge
- Open failure and hypothesis:
- Open questions (posted on the issue):

## Review rounds
<!-- Filled by the review-loop skill. One line per round; a resumed run reads it and continues. -->
| Round | MRS | Verdict | Findings (id: status) |
|---|---|---|---|

## Run journal
- 2026-12-05T11:53:20Z · implement-issue · 1 · failing test reproduced the rewrite (1 failed) · next: fix
- 2026-12-05T11:53:20Z · implement-issue · 2 · `write_artifacts` skips unchanged files; tests pass; rewrite test fails when writes are always skipped · next: verify
- 2026-12-05T11:53:20Z · implement-issue · 3 · `make verify` exit 0, tree clean; `make eval-gate` without `.ai/cache` leaves INDEX.json/MAP.md clean · next: PR
- 2026-12-05T12:01:30Z · review-pr · R1–R5 · shared `RepositoryContextScanner.index_unchanged` (indexer + check-index), `write_artifacts` returns only written files (cli prints them), corrupt-index and key tests, CHANGELOG cites #60; `make verify` exit 0, tree clean · next: human merge
