## Goal
A reviewed technical spec (no code) for running several agents in parallel safely. Output: `docs/specs/SPEC-AIF-12-parallel-agents.md` with `status: tech_grilling`, ready for the human architect gate.

## Why (evidence)
- Locks are declared in `docs/plans/*.md`, which are **git-tracked files on the agent's feature branch**. Agent A on branch `a` and agent B on branch `b` each commit a plan locking `packages/x/foo.py`; neither branch contains the other's plan, so `make check-locks` passes for both. The collision only appears at merge time — the thing locks were meant to prevent.
- The anti-flailing and session-isolation rules assume one working tree per agent, but nothing creates one; two agents in the same checkout share an index and working files.
- Stale locks: a crashed agent leaves `status: in_progress` forever; nothing expires it.
- Codegraph had to solve the same class of problem for its daemon and writer lock (`src/mcp/writer-lock.ts`, `src/sync/worktree.ts`, tests `concurrent-locking`, `daemon-pid-reuse`, `cli-unlock`): atomic acquisition, liveness checks that survive PID reuse, an explicit `unlock` command for stale locks, and worktree awareness. Useful prior art for failure modes — read its test names for the list of cases, not its code.

## Context to load
- `AGENTS.md` (lock section), `.ai/skills/03-development-execution.md` (or `.ai/skills/development-execution/SKILL.md` after AIF-05)
- `.ai/templates/02-system-design-spec.md`, `.ai/templates/03-execution-plan.md`
- `.ai/scripts/check-locks.py`
- `docs/specs/SPEC-002-context-router-resilience.md` (example of a finished spec)

## Scope (write the spec from `.ai/templates/02-system-design-spec.md`)
The spec must cover:
1. **Isolation model.** One `git worktree` per plan (e.g. `../<repo>-wt/<plan-id>`), created/removed by proposed `make agent-start ISSUE=<n>` / `make agent-finish`. What happens to `.ai/cache/`, `.codegraph/` and generated MCP configs per worktree.
2. **Lock registry options** — compare at least: (a) lock files under `$(git rev-parse --git-common-dir)/ai-locks/` (shared by all local worktrees, atomic `O_CREAT|O_EXCL`); (b) a remote ref namespace (`refs/ai-locks/<path-hash>`, atomic push) for agents on different machines/CI; (c) GitHub as registry (open PRs' changed files + issue assignee via `gh`). For each: atomicity, visibility across worktrees/machines, offline behavior, stale-lock recovery, cost per check.
3. **Granularity.** File vs directory vs domain locks; how `shared-read` mode (already in the template) is enforced or dropped.
4. **Liveness & stale locks.** TTL + heartbeat or owner PID/host check; a `make unlock PLAN=<id>` command; what a human sees.
5. **Failure modes table:** agent crash mid-plan, two agents start in the same second, network down, rebase/force-push, plan completed but branch unmerged, human edits a locked file.
6. **Migration** from today's `docs/plans/` locks (keep plans as the human-readable record; registry becomes the enforcement).
7. **Recommendation** with the smallest first step that removes the cross-branch blind spot, and a follow-up issue list (titles + acceptance criteria) for implementation.

## Out of scope
- Any code or Makefile change.

## Acceptance criteria
- [ ] `docs/specs/SPEC-AIF-12-parallel-agents.md` exists with frontmatter `status: tech_grilling` and all 7 sections above.
- [ ] The options table has one row per option and one column per criterion listed in section 2.
- [ ] The failure-modes table has ≥ 6 rows, each with detection + recovery.
- [ ] `git diff --stat master` shows only the spec file and the plan file.
- [ ] A comment on this issue links the spec and lists the open questions for the human architect.

## Suggested model tier
frontier (design/trade-offs). ~45 minutes.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-12-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-12-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-12: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
