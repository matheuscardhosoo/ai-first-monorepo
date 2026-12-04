---
plan_id: "PLAN-AIF-12-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/12"
epic_id: "AIF-12"
spec_id: "AIF-12"
status: "completed"
agent_id: "claude-sonnet-5-5"
created_at: "2026-12-04T00:00:00Z"
locked_files:
  - path: "docs/specs/SPEC-AIF-12-parallel-agents.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T00:00:00Z"
  - path: "docs/plans/PLAN-AIF-12-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T00:00:00Z"
---

# Execution plan: spec for parallel agents (worktrees + cross-branch lock registry)

Branch: `aif-12-parallel-agents-spec` (from `origin/master`).

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] Context files read: AGENTS.md, templates 02 and 03, `check-locks.py`, SPEC-002. The issue names `03-development-execution.md`, which does not exist; `implement-issue/SKILL.md` was read instead.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `docs/specs/SPEC-AIF-12-parallel-agents.md` | exclusive | The deliverable |
| `docs/plans/PLAN-AIF-12-01.md` | exclusive | This plan |

## 3. Test list
| Acceptance item | Proof command | Mutation-checked |
|---|---|---|
| Spec exists, `status: tech_grilling`, 7 sections | `grep` for frontmatter and the 7 headings | red before step 1 (file absent) |
| Options table: 3 rows x 5 criteria | `awk` table check | red before step 1 |
| Failure table >= 6 rows | `awk` row count | red before step 1 |
| `git diff --stat origin/master` shows only 2 files | the command | N/A |
| Comment on issue with spec link and open questions | REST `GET issues/12/comments` | N/A |

## 4. Steps
- [x] **Step 1:** Run the proof commands and see them fail (red).
- [x] **Step 2:** Write the spec — verify: proof commands pass.
- [x] **Step 3:** `make verify` — verify: exit 0.
- [x] **Step 4:** Commit, push, open PR, comment on the issue.

## 5. Rollback
```bash
git stash
make clean
# then set status: failed to release the locks
```

## Run journal
- 2026-12-04T00:00Z · implement-issue · plan · plan written, branch created · next: red check, write spec
- 2026-12-04T00:10Z · implement-issue · done · red check failed (file absent), spec written, proof passes · next: PR
