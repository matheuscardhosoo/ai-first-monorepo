---
plan_id: "PLAN-AIF-33-01"
issue: "#53"
epic_id: ""
spec_id: ""
status: "completed"
agent_id: "claude-opus-5-5-local-aif-33"
created_at: "2026-12-05T06:46:28Z"
last_checkpoint: "2026-12-05T12:30:00Z"
resume_count: 0
fix_attempts: {"type-check: mypy cannot find context_router in test_check_index.py": 1}
locked_files:
  - path: "docs/plans/PLAN-AIF-33-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T06:46:28Z"
  - path: "packages/common/tests/test_check_index.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T06:46:28Z"
  - path: ".ai/scripts/check-index.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T06:46:28Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-05T06:46:28Z"
  - path: ".ai/skills/git-workflow/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T06:46:28Z"
  - path: ".ai/skills/implement-issue/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T06:46:28Z"
  - path: "docs/guide/reference.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T06:46:28Z"
  - path: "docs/guide/how-it-works.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T10:00:00Z"
  - path: "CHANGELOG.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T11:20:00Z"
---

# Execution plan: AIF-33 make check-index

## 1. Pre-flight
- [x] Issue #53 has the `ready` label.
- [x] `make check-locks` passes.
- [x] Signatures verified: `RepositoryContextScanner.scan/build_topological_map/render_markdown_map`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| tests, script, Makefile, 2 skills, reference.md | exclusive | issue scope steps 1-6 |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| index matches -> 0 | test_check_index.py :: test_matching_index_passes | yes |
| AGENTS.md changed -> 1, message | test_check_index.py :: test_stale_index_fails | yes |
| only generated_at differs -> 0 | test_check_index.py :: test_generated_at_ignored | yes |
| INDEX.json missing -> 1 | test_check_index.py :: test_missing_index_fails | yes |

## 4. Steps
- [x] **Step 1:** failing tests — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 2:** .ai/scripts/check-index.py — verify: same, exit 0
- [x] **Step 3:** Makefile target + verify dep — verify: `make check-index`
- [x] **Step 4:** git-workflow bullet — verify: grep
- [x] **Step 5:** implement-issue edit — verify: grep
- [x] **Step 6:** docs/guide/reference.md — verify: `make check-docs`

## 5. Rollback
`git stash`; set status failed.

## Checkpoint
- Phase: done (steps 1-6 complete)
- Next: PR review
- Decisions: branch merged origin/master after PR #55 merged (no force-push). Added `docs/guide/how-it-works.md` (gate table row) to keep the guide true. Mutation proof: a no-op `execute_validation` fails all 4 tests (pass cases assert `checked_items == 2`).
- Failed approaches: first `make verify` failed on mypy (test imported `context_router` directly); fix 1: take `RepositoryContextScanner` from the loaded script module.
- Note: `make check-index` exits 2 on failure (GNU make status for a failed recipe); the script itself exits 1.

## Run journal
- 2026-12-05T06:46:28Z · implement-issue · plan · plan written · next: step 1
- 2026-12-05T06:46:50Z · implement-issue · lock · lock-acquire failed (origin refs/ai-locks 403) · stopped; no code written · next: human decision
- 2026-12-05T10:05Z · implement-issue · resume · local run; lock-acquire ok (8 locks) · next: step 1
- 2026-12-05T10:30Z · implement-issue · execute · steps 1-6 done; 1 fix attempt (mypy import) · next: verify, PR
- 2026-12-05T10:55Z · implement-issue · finish · make verify exit 0; mutation proof 4/4 fail · next: PR, lock-release
- 2026-12-05T11:20Z · implement-issue · resume · fix review round 1 (CHANGELOG line, nested worktree scan, MAP/invalid-JSON tests, return types); CHANGELOG.md locked · next: failing tests
- 2026-12-05T11:45Z · implement-issue · finish · review round 1 fixed: nested checkouts and .claude/worktrees/ skipped, 4 new tests, CHANGELOG line; make verify exit 0 · next: re-review
- 2026-12-05T12:05Z · implement-issue · resume · review round 2: .git-rule test, indexer follow-up issue, CHANGELOG wording · next: move nested fixture
- 2026-12-05T12:30Z · implement-issue · finish · review round 2 fixed: .git-rule test moved to nested/wt (mutation: 1 failed), CHANGELOG wording, FIX text, follow-up #57 filed; make verify exit 0 · next: re-review
