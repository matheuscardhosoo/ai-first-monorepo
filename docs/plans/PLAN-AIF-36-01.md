---
plan_id: "PLAN-AIF-36-01"
issue: "#61"
epic_id: "" # optional: EPIC-[000]
spec_id: "" # optional: SPEC-[000]
status: "completed"
agent_id: "claude-opus-5-5"
created_at: "2026-12-05T12:07:38Z"
last_checkpoint: "" # UTC ISO time of the last checkpoint; set after every commit (nightly-run)
resume_count: 0 # times a later run resumed this plan; max 3, then NEEDS-HUMAN
fix_attempts: 0 # fix attempts for the current failure; circuit breaker at 2
locked_files:
  - path: ".ai/scripts/agent-finish.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T12:07:38Z"
  - path: "CHANGELOG.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T12:07:38Z"
  - path: "docs/plans/PLAN-AIF-36-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T12:07:38Z"
  - path: "packages/common/tests/test_agent_worktree.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T12:07:38Z"
---

# Execution plan: Let agent-finish clean up after GitHub deletes a merged branch

## 1. Pre-flight
- [x] Issue has the `ready` label (or epic `product_approved` + spec `tech_approved`).
- [x] `make check-locks` passes.
- [x] Dependencies and signatures I will use are verified in the code or manifest.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/agent-finish.py` | exclusive | the fix in `finish` steps 1-2 |
| `packages/common/tests/test_agent_worktree.py` | exclusive | 3 new `FinishTest` cases |
| `CHANGELOG.md` | exclusive | one Fixed line |
| `docs/plans/PLAN-AIF-36-01.md` | exclusive | this plan |

Note: `agent-start` also wrote `origin/master` as a locked path. The issue body names it in backticks; it is not a file. I removed it from `locked_files`. `agent-finish` releases it with the other locks.

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| (a) HEAD on origin/master, branch deleted → 0, worktree removed, locks released | `test_agent_worktree.py :: FinishTest.test_deleted_branch_merged_into_master_is_cleaned_up` | yes: fails on master |
| (b) branch deleted, not merged, no merged PR → 1, worktree kept, "push it first" | `test_agent_worktree.py :: FinishTest.test_deleted_unmerged_branch_is_refused` | yes: guards the fix |
| (c) branch deleted, squash merged (PR merged) → 0, worktree removed | `test_agent_worktree.py :: FinishTest.test_deleted_branch_squash_merged_is_cleaned_up` | yes: fails on master |
| Existing `FinishTest` cases unchanged | `make test-domain DOMAIN=packages/common` | N/A |
| Gate | `make verify` | N/A |

## 4. Steps
- [x] **Step 1:** Failing tests first in `packages/common/tests/test_agent_worktree.py` → `FinishTest`: cases (a), (b), (c) from the issue. Verify: `make test-domain DOMAIN=packages/common` fails on the new tests only.
- [x] **Step 2:** `.ai/scripts/agent-finish.py` step 1: when `git fetch <remote> <branch>` fails, fetch `<remote> master`. Treat the branch as pushed when HEAD is an ancestor of `<remote>/master` or `pr_merged(branch)` is True, and go on. Otherwise keep today's refusal and message. A branch that is still on origin keeps today's behavior unchanged. Step 2 must not push the plan status to a deleted branch: skip that push when the branch is gone and the plan is merged (master already has the plan).
- [x] **Step 3:** One line in `CHANGELOG.md` under `## [Unreleased]` → Fixed.

## 5. Rollback
```bash
git stash            # or: git checkout -- <locked paths>
make clean
# then set status: failed (or rolled_back) to release the locks
```

## Checkpoint
<!-- Rewritten after every commit (nightly-run → Checkpoint protocol). A resumed run starts here. -->
- Last finished step: 3
- Next step: PR review by a human
- Open failure and hypothesis:
- Open questions (posted on the issue):

## Review rounds
<!-- Filled by the review-loop skill. One line per round; a resumed run reads it and continues. -->
| Round | MRS | Verdict | Findings (id: status) |
|---|---|---|---|

## Run journal
- 2026-12-05T12:10Z · implement-issue · plan · locks checked, test list written, bogus `origin/master` lock dropped · next: red tests
- 2026-12-05T12:20Z · implement-issue · step 1-3 · red: (a) and (c) failed on master, (b) passed (guards the refusal); green after the fix; CHANGELOG line added · next: acceptance + make verify
- 2026-12-05T12:35Z · implement-issue · finish · new tests fail on master's script for (a) and (c); make verify exit 0; self-review APPROVE-RECOMMENDED, 0 findings · next: open PR, agent-finish
