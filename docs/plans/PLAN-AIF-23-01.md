---
plan_id: "PLAN-AIF-23-01"
issue: "#38"
epic_id: ""
spec_id: "SPEC-AIF-12"
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-23"
created_at: "2026-12-04T18:37:55Z"
last_checkpoint: "2026-12-04T18:43:20Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/scripts/agent-start.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:37:55Z"
  - path: ".ai/scripts/agent-finish.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:37:55Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:37:55Z"
  - path: ".claude/skills/implement-issue/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:37:55Z"
  - path: ".ai/skills/implement-issue/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:37:55Z"
  - path: "packages/common/tests/test_agent_worktree.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:37:55Z"
  - path: "docs/plans/PLAN-AIF-23-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:37:55Z"
---

# Execution plan: make agent-start and agent-finish, one worktree per plan (AIF-23)

Issue #38 (`ready`), SPEC-AIF-12 slice S3, section 1 and failure F5. Q4 answer (A): rebuild `.codegraph/` per worktree. Depends on AIF-22 (on this branch).
Batch run: work stays on `aif-ready-batch` (no own branch, no PR from this plan).

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] APIs read: `lock_registry.acquire`, `release`, `read_registry`; `nightly-queue.py` helpers `issue_id`, `proposed_branch`, `paths_in_body` (read-only reuse).

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/agent-start.py` | exclusive | new: scope steps 1-2 |
| `.ai/scripts/agent-finish.py` | exclusive | new: scope step 3 |
| `Makefile` | exclusive | two targets |
| `.claude/skills/implement-issue/SKILL.md` | exclusive | scope step 4 (symlink to `.ai/skills`) |
| `.ai/skills/implement-issue/SKILL.md` | exclusive | the path git tracks for the same file |
| `packages/common/tests/test_agent_worktree.py` | exclusive | new: scope step 5 |
| `docs/plans/PLAN-AIF-23-01.md` | exclusive | this plan |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Failure after each of the 5 start steps leaves no worktree, plan file or lock | test_agent_worktree.py :: StartRollbackTest.test_failure_after_each_step_leaves_nothing | yes (no lock release in rollback → red) |
| Happy path: worktree on `origin/master`, plan written, locks held, path printed | test_agent_worktree.py :: StartTest.test_start_creates_worktree_plan_and_locks | |
| Issue without `ready` is refused, nothing created | test_agent_worktree.py :: StartTest.test_not_ready_creates_nothing | |
| `agent-finish` on a dirty tree exits non-zero and keeps the worktree | test_agent_worktree.py :: FinishTest.test_dirty_tree_refused | yes (dirty check off → red) |
| Unpushed commits are refused | test_agent_worktree.py :: FinishTest.test_unpushed_refused | |
| Unmerged branch keeps worktree unless force; locks released, status set | test_agent_worktree.py :: FinishTest.test_unmerged_keeps_worktree_and_releases_locks / test_force_removes_unmerged_worktree | yes (merged forced true → red) |
| Two worktrees have separate `.ai/cache/` (different inode) | test_agent_worktree.py :: StartTest.test_two_worktrees_have_separate_caches | |
| `make verify` exit 0 | command | n/a |

## 4. Steps
- [x] **Step 1:** `make agent-start ISSUE=<n>` with all-or-nothing rollback — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 2:** per-worktree setup: `make index-context`, codegraph sync when `.codegraph/` is used, MCP config generator; no cache copy — verify: same
- [x] **Step 3:** `make agent-finish PLAN=<id>`: refuse dirty/unpushed, set status, release locks, remove worktree (unmerged kept unless `FORCE=1`) — verify: same
- [x] **Step 4:** implement-issue steps 2, 3 and 8 use the two targets — verify: `make check-agent-docs`
- [x] **Step 5:** tests with a temp repo and bare origin, `ready` check stubbed — verify: `make test-domain DOMAIN=packages/common`

## 5. Rollback
```bash
git checkout -- Makefile .ai/skills/implement-issue/SKILL.md
rm -f .ai/scripts/agent-start.py .ai/scripts/agent-finish.py packages/common/tests/test_agent_worktree.py
make lock-release PLAN=PLAN-AIF-23-01
```

## Checkpoint
- Last finished step: all steps; `make verify` passes
- Next step: none
- Open failure and hypothesis:
- Open questions (posted on the issue):

## Review rounds
| Round | MRS | Verdict | Findings (id: status) |
|---|---|---|---|

## Run journal
- 2026-12-04T18:37:55Z · implement-issue · plan · plan written, locks listed · next: check-locks, lock-acquire, tests
- 2026-12-04T18:43:20Z · implement-issue · red · 16 tests in test_agent_worktree.py fail: scripts missing · next: implement
- 2026-12-04T18:43:20Z · implement-issue · green · agent-start.py, agent-finish.py, Makefile targets, implement-issue steps 2/3/8; 16 tests pass; 3 mutations turn tests red · next: verify
- 2026-12-04T18:43:20Z · implement-issue · notes · tracked path `.ai/skills/implement-issue/SKILL.md` added to locks (`.claude/skills` is a symlink). Code graph step runs `make code-index` only when `.codegraph/` exists and the target exists (AIF-08 not merged). `release_on: "merge"` in a plan keeps locks until merge (Q3). Merge check: ancestor of origin/master or a merged PR via gh REST (squash merges) · next: none
- 2026-12-04T18:43:20Z · implement-issue · finish · `make verify` exit 0; status completed; locks released · next: none
