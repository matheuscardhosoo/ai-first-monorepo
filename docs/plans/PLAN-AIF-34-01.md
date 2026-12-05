---
plan_id: "PLAN-AIF-34-01"
issue: "#57"
epic_id: "" # optional: EPIC-[000]
spec_id: "" # optional: SPEC-[000]
status: "completed"
agent_id: "claude-opus-5-5-local-aif-34"
created_at: "2026-12-05T11:21:06Z"
last_checkpoint: "2026-12-05T11:40:00Z" # UTC ISO time of the last checkpoint; set after every commit (nightly-run)
resume_count: 0 # times a later run resumed this plan; max 3, then NEEDS-HUMAN
fix_attempts: 0 # fix attempts for the current failure; circuit breaker at 2
locked_files:
  - path: "CHANGELOG.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:30:00Z"
  - path: ".ai/scripts/check-index.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:21:06Z"
  - path: "docs/plans/PLAN-AIF-34-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:21:06Z"
  - path: "packages/common/tests/test_check_index.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:21:06Z"
  - path: "packages/context-router/context_router/engine.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:21:06Z"
  - path: "packages/context-router/context_router/indexer.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:21:06Z"
  - path: "packages/context-router/context_router/watcher.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:21:06Z"
  - path: "packages/context-router/tests/test_resilience.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T12:10:00Z"
  - path: "packages/context-router/tests/test_indexer.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:21:06Z"
---

# Execution plan: Skip AGENTS.md files in nested worktrees when building the index

## 1. Pre-flight
- [x] Issue has the `ready` label (or epic `product_approved` + spec `tech_approved`).
- [x] `make check-locks` passes.
- [x] Dependencies and signatures I will use are verified in the code or manifest.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/context-router/context_router/indexer.py` | exclusive | Step 2: shared skip helper, used in `scan` |
| `packages/context-router/context_router/engine.py` | exclusive | Step 3: use the helper in `sync_index` |
| `packages/context-router/context_router/watcher.py` | exclusive | Step 3: use the helper in `_discover_agents_files` |
| `packages/context-router/tests/test_indexer.py` | exclusive | Step 1: 2 new tests |
| `.ai/scripts/check-index.py` | exclusive | Step 4: remove the duplicated filter |
| `packages/common/tests/test_check_index.py` | exclusive | Step 4: must keep passing (no planned edit) |
| `packages/context-router/tests/test_resilience.py` | exclusive | Review finding 1: engine and watcher skip tests |
| `CHANGELOG.md` | exclusive | Hard rule 12: one `[Unreleased]` line |
| `docs/plans/PLAN-AIF-34-01.md` | exclusive | This plan |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Scanner skips a directory with a `.git` entry | `packages/context-router/tests/test_indexer.py :: test_scanner_skips_nested_checkout` | yes: helper returns False for nested checkouts → test fails |
| Scanner skips `.claude/worktrees/` without `.git` | `packages/context-router/tests/test_indexer.py :: test_scanner_skips_claude_worktrees` | yes: same mutation → test fails |
| Check and indexer agree (step 4) | `packages/common/tests/test_check_index.py` (existing tests) | N/A — existing tests |
| Probe worktree does not change `MAP.md`/`INDEX.json` | command: probe in issue acceptance item 3, then `make check-index` | N/A — command |
| Sync engine skips nested checkouts | `packages/context-router/tests/test_resilience.py :: test_sync_index_skips_nested_checkouts` | yes: old filter in `engine.py` → test fails |
| Watcher skips nested checkouts | `packages/context-router/tests/test_resilience.py :: test_watcher_skips_nested_checkouts` | yes: old filter in `watcher.py` → test fails |
| All gates | `make verify` | N/A — command |

## 4. Steps
- [x] **Step 1:** Write a failing test in `packages/context-router/tests/test_indexer.py`. Add a directory `nested/wt/` with a `.git` file and an `AGENTS.md` to a fixture repo. Assert that `RepositoryContextScanner(root).scan()` returns no domain under `nested/wt`. Add a second case: `.claude/worktrees/wt/AGENTS.md` with no `.git` file is also skipped.
- [x] **Step 2:** Add one shared helper in `indexer.py` that says if a directory must be skipped: its name is in `IGNORE_DIRS`, it holds a `.git` entry and is not the repo root, or its path relative to the root starts with `.claude/worktrees`. Use it in `RepositoryContextScanner.scan`.
- [x] **Step 3:** Use the same helper in the `os.walk` loops of `engine.py` and `watcher.py`.
- [x] **Step 4:** After PR #56 merges: delete `_in_nested_checkout` and `_own_files` from `.ai/scripts/check-index.py`, and pass `scanner.scan()` directly. Keep the tests in `packages/common/tests/test_check_index.py`; they must still pass. Remove the nested-worktree sentence from its `FIX` text.

## 5. Rollback
```bash
git stash            # or: git checkout -- <locked paths>
make clean
# then set status: failed (or rolled_back) to release the locks
```

## Checkpoint
<!-- Rewritten after every commit (nightly-run → Checkpoint protocol). A resumed run starts here. -->
- Last finished step: Step 4
- Next step: open the PR
- Open failure and hypothesis: none
- Open questions (posted on the issue): none

## Review rounds
<!-- Filled by the review-loop skill. One line per round; a resumed run reads it and continues. -->
| Round | MRS | Verdict | Findings (id: status) |
|---|---|---|---|

## Run journal
- [timestamp] · [skill] · [step] · [what was done / failure + hypothesis] · next: [...]
- 2026-12-05T11:21Z · implement-issue · start · agent-start blocked by stale PLAN-AIF-33-01 locks (PR #56 merged); human approved make lock-release PLAN=PLAN-AIF-33-01 · next: plan
- 2026-12-05T11:30Z · implement-issue · plan · removed non-file paths that agent-start parsed from the issue (AGENTS.md, nested/wt, .claude/worktrees*); added CHANGELOG.md; re-took 8 locks · next: step 1
- 2026-12-05T11:35Z · implement-issue · steps 1-4 · 2 new tests red then green; mutation (helper returns False) fails both; engine, watcher and check-index use the scanner rule · next: acceptance
- 2026-12-05T11:40Z · implement-issue · acceptance · probe in .claude/worktrees/probe: MAP.md unchanged, INDEX.json only generated_at, make check-index exit 0 · next: make verify, PR
- 2026-12-05T12:15Z · review-pr · fix · finding 1: engine and watcher tests added, each mutation-checked; finding 2: CHANGELOG line names all 4 call sites; finding 3 (unchanged lock on test_check_index.py) kept: the issue scope names it · next: verify, push
