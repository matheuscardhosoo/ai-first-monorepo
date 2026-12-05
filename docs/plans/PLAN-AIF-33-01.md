---
plan_id: "PLAN-AIF-33-01"
issue: "#53"
epic_id: ""
spec_id: ""
status: "in_progress"
agent_id: "claude-opus-5-5-local-aif-33"
created_at: "2026-12-05T06:46:28Z"
last_checkpoint: "2026-12-05T06:46:50Z"
resume_count: 0
fix_attempts: {}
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
---

# Execution plan: AIF-33 make check-index

## 1. Pre-flight
- [x] Issue #53 has the `ready` label.
- [ ] `make check-locks` passes.
- [x] Signatures verified: `RepositoryContextScanner.scan/build_topological_map/render_markdown_map`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| tests, script, Makefile, 2 skills, reference.md | exclusive | issue scope steps 1-6 |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| index matches -> 0 | test_check_index.py :: test_matching_index_passes | no |
| AGENTS.md changed -> 1, message | test_check_index.py :: test_stale_index_fails | no |
| only generated_at differs -> 0 | test_check_index.py :: test_generated_at_ignored | no |
| INDEX.json missing -> 1 | test_check_index.py :: test_missing_index_fails | no |

## 4. Steps
- [ ] **Step 1:** failing tests — verify: `make test-domain DOMAIN=packages/common`
- [ ] **Step 2:** .ai/scripts/check-index.py — verify: same, exit 0
- [ ] **Step 3:** Makefile target + verify dep — verify: `make check-index`
- [ ] **Step 4:** git-workflow bullet — verify: grep
- [ ] **Step 5:** implement-issue edit — verify: grep
- [ ] **Step 6:** docs/guide/reference.md — verify: `make check-docs`

## 5. Rollback
`git stash`; set status failed.

## Checkpoint
- Phase: plan, BLOCKED at lock acquisition (step 0 of 6)
- Next: human decides whether to proceed without the lock registry, then resume at step 1 (failing tests)
- Decisions: base is origin/aif-ready-batch (stacked on PR #55).
- Failed approaches: `make lock-acquire PLAN=PLAN-AIF-33-01` -> origin unreachable for refs/ai-locks push (HTTP 403 via the cloud proxy; branch push works). implement-issue step 3.5 says stop. `make check-locks` passes (no collision).

## Run journal
- 2026-12-05T06:46:28Z · implement-issue · plan · plan written · next: step 1
- 2026-12-05T06:46:50Z · implement-issue · lock · lock-acquire failed (origin refs/ai-locks 403) · stopped; no code written · next: human decision
