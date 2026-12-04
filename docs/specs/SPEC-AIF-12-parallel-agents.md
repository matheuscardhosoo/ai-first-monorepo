---
spec_id: "SPEC-AIF-12"
epic_id: "AIF-12"
title: "Parallel agents: git worktrees and a lock registry that works across branches"
status: "tech_grilling" # draft | tech_grilling | tech_approved | implemented
target_paths: [".ai/scripts", "Makefile", "docs/plans", "AGENTS.md"]
adrs: []
tech_approved_by: "" # set by a human only
tech_approved_at: "" # set by a human only
---

# Spec: Parallel agents with worktrees and a cross-branch lock registry

> Design only. This spec contains no code and no Makefile change. The GitHub issue #12 is the approved Epic (label `ready`).

## Context and goals

- **Context:** Locks live in `docs/plans/*.md`. These files are tracked by git on each agent's feature branch. `.ai/scripts/check-locks.py` reads only the plans in the current working tree. Agent A on branch `a` and agent B on branch `b` never see each other's plan, so `make check-locks` passes for both. The collision appears at merge time.
- **Goals:**
  1. Give each agent its own working tree.
  2. Make a lock visible to every agent before it edits a file, whatever the branch or machine.
  3. Recover from crashed agents without a silent overwrite.
- **Non-goals:** any code or Makefile change (this issue); merge-queue design; locking of files outside `apps/` and `packages/` (docs are reconciled by review); access control between humans.
- **Prior art (failure-mode list only):** Codegraph tests `concurrent-locking`, `daemon-pid-reuse` and `cli-unlock` name the cases: atomic acquisition, liveness that survives PID reuse, an explicit unlock command, and worktree awareness. The cases map to sections 2, 4 and 5 below.
- **Prior art (overlap rules): Concord MCP** (`get-concord-ai/concord-mcp` v0.26.0, MIT, reviewed read-only on 2026-12-04). Concord stores claims in a SQLite file in the main checkout; linked worktrees share it through git's `commondir`, which is option (a) below. Agents on other machines see each other only through a hosted service (Concord Cloud) that needs a sign-in. A claim records and warns; two concurrent claims on one file both succeed. Telemetry is on by default. It is not adopted: it does not give an atomic cross-machine lock, and our nightly runs are on separate cloud machines. Five of its rules are adopted: path normalization (section 3), segment-based directory matching (section 3), block-versus-warn conflict levels (section 3), an edit-time hook (F10, slice S5), and idempotent re-acquire that extends a plan's locks (section 4, slice S1).
- **Note on context:** the issue names `.ai/skills/03-development-execution.md`. This file does not exist. The matching rules are in `AGENTS.md` section 4 and `.ai/skills/implement-issue/SKILL.md`.

## 1. Isolation model

**Rule:** one `git worktree` per plan. Two agents never share an index or a working file.

| Item | Design |
|---|---|
| Location | `../<repo>-wt/<plan-id>` (sibling of the main checkout, outside the repo tree) |
| Branch | `<id-lowercase>-<slug>`, created from `origin/master` by `make agent-start` |
| `make agent-start ISSUE=<n>` | 1. Check the `ready` label. 2. `git fetch origin master`. 3. `git worktree add -b <branch> ../<repo>-wt/<plan-id> origin/master`. 4. Write `PLAN-<id>-01.md` from the template. 5. Acquire the locks (section 2). 6. Print the worktree path. Steps 1-5 are all-or-nothing: on failure, remove the worktree and release the locks. |
| `make agent-finish PLAN=<id>` | 1. Refuse if the tree is dirty or unpushed. 2. Set plan `status: completed` (or `failed`). 3. Release the locks. 4. `git worktree remove`. A branch that is not merged keeps its worktree unless `--force` is given (see failure F5). |
| `.ai/cache/` | Per worktree. It is git-ignored, so each worktree gets its own copy. `make index-context` rebuilds it on first use (cost: seconds). Sharing one cache between worktrees would mix branches and is rejected. |
| `.codegraph/` | Per worktree, for the same reason: the graph describes one checkout. `agent-start` runs the initial sync. A shared read-only seed copy is a later optimization (open question Q4). |
| Generated MCP configs | Generated into the worktree by `agent-start` with absolute paths of that worktree. They are never committed. |
| Lock registry | Not per worktree. It is shared (section 2). |

## 2. Lock registry options

Criteria (columns): atomicity, visibility across worktrees and machines, offline behavior, stale-lock recovery, cost per check.

| Option | Atomicity | Visibility (worktrees / machines) | Offline behavior | Stale-lock recovery | Cost per check |
|---|---|---|---|---|---|
| (a) Lock files in `$(git rev-parse --git-common-dir)/ai-locks/` | Strong. `open(O_CREAT\|O_EXCL)` is atomic on a local file system. Not safe on NFS. | All local worktrees of one clone: yes. Other machines, CI, cloud sandboxes: no. | Works fully. | Owner record `{pid, pid-start-time, host, lease_until}`. Same host: liveness check is reliable. Other host: only the TTL applies. `make unlock` clears it. | One `readdir` + small reads: under 1 ms. |
| (b) Remote refs `refs/ai-locks/<encoded-path>` | Strong. A push that creates a ref fails if the ref exists (server-side compare-and-swap). Renew and steal use `--force-with-lease=<ref>:<old-sha>`. | All worktrees and all machines that can reach `origin`. | Cannot acquire. Fail closed by default. A human can allow a local-only lock with `AI_LOCKS_OFFLINE=1`; it is reconciled on the next online run. | Lock commit holds `{plan, agent, host, lease_until}`. After `lease_until` + grace, another agent can steal by compare-and-swap. `make unlock` deletes the ref. | One `git ls-remote origin 'refs/ai-locks/*'`: one network round trip (about 0.2-1 s). |
| (c) GitHub as registry (open PRs' changed files + issue assignee via `gh`/REST) | None. Two agents can read "free" at the same time. The check is advisory. | All machines. Sees only work that already has a PR or an assignee. | Cannot check. | Self-healing: a closed PR frees the files. A stale open PR blocks until a human closes it. | Several REST calls (PR list + files per PR). Rate limited. Slowest. |

Notes:
- Ref names: git forbids a ref `refs/ai-locks/a` and `refs/ai-locks/a/b` at the same time. The encoded path replaces `/` with `__`, so every lock is a flat name and the client can compare prefixes. Paths longer than 200 characters use `<first-80-chars>--<sha1>`. The issue suggests a path hash; the readable name is preferred because `git ls-remote` then shows who holds what and prefix checks need no object fetch.
- A ref must point to an object. The lock is a tiny commit with no files (empty tree, parent none). Its message holds the owner record as JSON. It is created with `git commit-tree`, so no branch and no checkout are needed.
- Refs under `refs/ai-locks/` are outside `refs/heads/` and `refs/tags/`, so branch protection and release tooling ignore them. Whether the agent token may push there is open question Q1.

## 3. Granularity

| Level | Lock key | Pro | Con |
|---|---|---|---|
| File | `path` | Matches the template and `check-locks.py` today. Least blocking. | Many refs per plan. Does not stop two plans from changing one public contract through different files. |
| Directory | `dir/` prefix | Few locks. | Blocks unrelated work in the same package. |
| Domain | `packages/<name>` | One lock per plan. Matches the `AGENTS.md` domain boundary. | Coarse. Serializes all work in a hot package. |

**Decision (proposed):** keep file locks as the unit stored in the registry. Allow a plan to list a directory path ending in `/`. A directory lock conflicts with any file lock below it, and with the same or a parent directory. The check is a prefix comparison on the encoded names. No new domain level is added in the first step.

**Path normalization (lock key).** Today `check-locks.py` only trims whitespace and converts separators, so `./packages/x/a.py` and `packages/x/a.py` do not collide, and on macOS `Packages/X/a.py` names the same file as `packages/x/a.py` without colliding. Every path is normalized before it is stored or compared:
1. Trim, convert `\` to `/`, collapse `//`, resolve `.` and `..` segments, drop a leading `./` and a trailing `/` (a directory lock keeps its trailing `/` as a separate flag, not in the key).
2. Reject a path that is absolute, leaves the repo (`../`), or enters `.git/` (see Security).
3. Compare case-insensitively on every platform. Clones of this repo live on macOS (case-insensitive file system) and Linux; a key that is unique only by case would collide on a Mac anyway. The stored key keeps the plan's spelling for messages.
4. Symlinks are not followed: lock keys are repository paths, not file-system paths.

**Directory matching.** A directory lock `d/` covers path `p` only when `p` equals `d` or starts with `d` + `/`, compared by whole segments. So `packages/auth/` covers `packages/auth/src/x.py` but not `packages/auth-client/x.py`. A plan may not lock the repository root.

**Conflict levels.**

| Overlap between two active plans | Level | Effect |
|---|---|---|
| Same normalized path | conflict | `lock-acquire` and `check-locks` exit non-zero. |
| A directory lock covers the other plan's path | conflict | Same as above. |
| Different files in the same domain (`apps/<name>` or `packages/<name>`) | warning | Printed with both plans; exit code 0. The agent records the warning in its plan journal. |

The warning gives early notice of two plans that change one public contract through different files (the file-level con in the table above) without serializing a whole package. Promoting it to a conflict for public-contract files (`index.ts`, `api.go`, `__init__.py`) is open question Q6.

**`shared-read` mode (open in the template, not enforced today):** drop it from enforcement. A reader needs no lock because the worktree is isolated and reads a fixed commit. Keep the word in the template as documentation only, and make `check-locks` warn when a plan uses it. Rationale: enforcing it needs a reader count and a writer-wait rule, which adds a second state machine for no observed collision.

## 4. Liveness and stale locks

**Lease model (applies to options (a) and (b)):**
- Every lock record has `lease_until` (UTC). Default TTL: 4 hours (proposed; open question Q2).
- Heartbeat: `make agent-heartbeat` renews all locks of a plan. It runs automatically from `agent-start`'s wrapper after each commit and from the Makefile targets `lint`, `test` and `verify` (they already run during work). An agent that makes no progress for 4 hours loses the lock. This matches the intent of the 2-attempt circuit breaker: a stuck agent should stop holding files.
- A PID check is used only inside option (a) and only on the same host. It compares PID and process start time, so a reused PID is not read as alive (the `daemon-pid-reuse` case).
- Re-acquire is idempotent: `lock-acquire` for a plan that already holds some of the paths renews them, acquires only the new ones, and prints the paths it added. An agent that finds mid-plan that it needs one more file adds it to `locked_files` and runs `lock-acquire` again; it does not release and re-take its existing locks.
- Every `lock-acquire` and `check-locks` run prints how many active plans it compared against. A clean result is true only at that moment; the edit-time hook (F10) checks again before each edit.
- Steal rule: a lock whose `lease_until` + 10 minutes is past can be taken by another agent with a compare-and-swap on the old value. The thief writes the previous owner into the new lock record and into its own plan journal.

**`make unlock PLAN=<id>`:**
1. Print the holder (plan, agent, host, age, `lease_until`, branch, last commit time on that branch).
2. If the lease is not expired, require `--force` and a typed confirmation. An agent never passes `--force`: only a human does.
3. Delete the registry entries of that plan. Set the plan file to `status: failed` with a journal line, in the holder's branch if reachable, else print the line for the human.

**What a human sees:**
- `make locks` (new, read-only): a table of path, plan, agent, host, age, time left, state `live | expiring | expired | orphan`.
- `make check-locks` on a conflict: names the holder, the time left and the exact `make unlock` command. It exits non-zero. Text follows the existing violation format (`file`, `rule`, `message`, `fix`).
- `orphan` means a registry entry with no plan file on any known branch.

## 5. Failure modes

| # | Failure | Impact | Detection | Recovery |
|---|---|---|---|---|
| F1 | Agent crashes mid-plan | Lock held, files untouched or half edited | Lease passes `lease_until` with no heartbeat. `make locks` shows `expired`. | Another agent steals after grace. Half edits stay on the crashed branch. A human runs `make unlock PLAN=<id>`, then decides: resume the worktree or discard it. |
| F2 | Two agents start in the same second | Both want the same file | Registry create is atomic: one create wins. The loser gets "exists" with the owner record. | The loser stops and reports the holder. It does not retry in a loop. Acquire all locks in sorted path order and release all on first failure, so two agents cannot deadlock. |
| F3 | Network down | Option (b) cannot read or write | `ls-remote` or push fails or times out (10 s). | Fail closed: no edit of `apps/` or `packages/` starts. A human may set `AI_LOCKS_OFFLINE=1`; the lock goes to option (a) only and is pushed on the next online `make check-locks`. On a conflict then, the later acquirer stops. |
| F4 | Rebase or force-push of the branch | Plan file changes or disappears in git history; registry still holds the lock | Registry owner record stores `plan_id` and `branch`. `make locks` flags `orphan` if no branch has the plan. | The registry, not the branch, is the source of truth. Re-run `make agent-heartbeat` after a rebase. Lock paths never move with a rebase. |
| F5 | Plan `completed` but branch not merged | Lock released while the change is still unmerged. A second agent can edit the same files and conflict at merge. | `agent-finish` compares the branch with `origin/master`; `make locks --unmerged` lists completed plans whose branch is not merged. | Keep the lock until merge for plans that touch a public contract (`release_on: merge`). Default is `release_on: pr_open`, and the PR conflict is caught by `pr-lifecycle` step 4. Open question Q3. |
| F6 | Human edits a locked file | Silent overlap with an agent's plan | `pre-commit` hook reads the registry and warns on a staged path locked by another plan. CI runs the same check on the PR diff. | The human takes the lock (`make unlock` + own plan) or waits. The hook warns; it does not block a human (a human can pass `--no-verify`). CI blocks the PR. |
| F7 | Registry and plans disagree (entry without plan, or plan `in_progress` without entry) | Enforcement gap or a false block | `check-locks` compares both sides on every run and reports `drift`. | Plan file is the human-readable record. If the entry is missing, re-acquire. If the plan is missing, `make unlock`. |
| F8 | Clock skew between machines | Lease ends early or late | Compare `lease_until` with the server time of the registry (push time for (b)), not the local clock. For (a), a single host: local time is enough. | Use grace of 10 minutes. Skew above the grace is reported as a warning. |
| F9 | Registry ref deleted or rewritten by someone with push rights | Lock lost | `ls-remote` shows no entry while the plan is `in_progress`. Reported as `drift` (F7). | Re-acquire. The registry is not a security boundary (see Security). |
| F10 | Agent edits a file it did not lock, or a file locked by another plan | Overlap starts during work, after the plan-time check passed | A Claude Code `PreToolUse` hook on `Edit`, `Write` and `MultiEdit` under `apps/` or `packages/` reads the registry (local cache, refreshed at most every 60 s). Locked by another plan: exit 2, which denies the edit, with the holder in the message. Not locked by anyone: warn and ask the agent to add the path and re-acquire. Locked by its own plan: allow. Plan unknown (no plan id in the worktree): warn only, never block. | The agent adds the path to `locked_files` and runs `lock-acquire`, or stops and reports the holder. |
| F11 | One file named two ways in two plans (`./a`, `a`, `A` on macOS) | Collision not detected | Normalization of section 3 makes both keys equal. | None needed after normalization; a test covers each spelling. |

## 6. Migration

Principle: plans in `docs/plans/` stay as the human-readable record and the approval trail. The registry becomes the enforcement. Plans keep the same frontmatter, so no plan is rewritten.

| Phase | Change | Rollback |
|---|---|---|
| M0 (today) | `check-locks` reads `docs/plans/` of the current tree. | n/a |
| M1 | Add the registry code and a new `make lock-acquire` / `make lock-release` pair that reads `locked_files` from the plan. `check-locks` also reads the registry and reports `drift`, as a warning only. Existing plans keep working. | Remove the warning. |
| M2 | `implement-issue` step 3 calls `lock-acquire` after `check-locks`. `check-locks` fails on a registry conflict. Plans that are `in_progress` at cut-over are registered once by a human-run `make lock-adopt`. | Switch `check-locks` back to warning. |
| M3 | `make agent-start`, `agent-finish`, `unlock`, `locks`, heartbeat. `AGENTS.md` section 4 and the skill text are updated. | Keep M2 behavior. |
| M4 | CI runs `check-locks` on the PR diff against the registry (F6). Part of `make verify` as a dependency, never in workflow YAML. | Remove the dependency. |

Compatibility: `check-locks.py` keeps its parser and its violation format. The registry reader is a second source passed to the same collision function.

## 7. Recommendation

**Choose (b), remote refs, as the registry of record. Use (a) as a local fast path and offline fallback. Use (c) only as a warning in CI.**

Reason: today's agents run on several machines and in cloud sandboxes with separate clones, and option (a) cannot see them. Option (b) is the only option that is both atomic and visible across machines. Option (c) cannot be atomic.

**Smallest first step (slice S1):** a read-and-write registry in `refs/ai-locks/` with three commands (`lock-acquire`, `lock-release`, `check-locks` reading the registry), file-level locks, 4-hour lease, no worktree automation, no heartbeat, `make unlock` as a human command. This alone closes the cross-branch blind spot. It needs no change in how agents branch.

### Follow-up issues (titles and acceptance criteria)

| # | Title | Acceptance criteria |
|---|---|---|
| S1 | `AIF-?: Add a remote-ref lock registry and make check-locks read it` | (1) Two agents on two clones that lock the same path: the second `make lock-acquire` exits non-zero and names the holder. Proof: a test with two temp clones and a bare origin. (2) A test for two concurrent acquires of the same path: exactly one wins. (3) `check-locks` output keeps the existing violation format. (4) Paths are normalized as in section 3: a test locks `packages/x/a.py` and tries `./packages/x/a.py`, `packages/x//a.py`, `packages/y/../x/a.py` and `Packages/X/a.py`; each attempt is refused. (5) Re-running `lock-acquire` for the same plan with one extra path succeeds, keeps the old locks and prints only the new path. (6) `make verify` passes. |
| S2 | `AIF-?: Add lease, heartbeat and make unlock` | (1) A lock past `lease_until` + grace can be stolen; a live lock cannot. Proof: tests with an injected clock. (2) `make unlock PLAN=<id>` without `--force` refuses a live lock. (3) `make locks` prints the table of section 4. |
| S3 | `AIF-?: Add make agent-start and agent-finish (worktree per plan)` | (1) `agent-start ISSUE=<n>` creates the worktree, the plan and the locks, or none of them (test: inject a failure at each step). (2) `agent-finish` refuses a dirty tree. (3) `.ai/cache/` and `.codegraph/` are not shared between two worktrees (test). |
| S4 | `AIF-?: Add directory locks, domain warnings and drop shared-read enforcement` | (1) A directory lock conflicts with a file lock below it. (2) `packages/auth/` does not conflict with `packages/auth-client/x.py` (test). (3) Two plans with different files in one domain: warning, exit 0. (4) `check-locks` warns on `mode: shared-read`. (5) Template text updated. |
| S5 | `AIF-?: Check locked paths at edit time, in pre-commit and in CI` | (1) `PreToolUse` hook: an `Edit` of a file locked by another plan exits 2 and names the holder; an edit of the agent's own locked file passes; an edit with no plan id only warns (tests feed hook JSON on stdin). (2) Staged path locked by another plan: the pre-commit hook prints a warning. (3) CI check on the PR diff fails on a conflict. (4) All three call one collision function; it is a `make verify` dependency and workflow YAML has no check logic. (5) The hook is registered in tracked `.claude/settings.json`. |
| S6 | `AIF-?: Adopt existing in_progress plans into the registry` | (1) `make lock-adopt` registers each `in_progress` plan once and is idempotent. (2) `drift` report is empty after adoption. |

Order: S1 -> S2 -> S3 -> S4 / S5 / S6 (S4-S6 are independent).

## Open questions for the human architect

1. **Q1 - Push rights.** May the agent token push to `refs/ai-locks/*`? Options: (A) yes, as proposed (recommended); (B) use a dedicated lock repository; (C) use option (a) only and accept the single-machine limit.
2. **Q2 - Lease length.** 4 hours default? Options: (A) 4 h with heartbeat (recommended); (B) 1 h; (C) no TTL and human unlock only.
3. **Q3 - Release moment.** Release locks at PR open or at merge? Options: (A) PR open by default, merge for public contracts (recommended); (B) always at merge; (C) always at PR open.
4. **Q4 - Per-worktree cache cost.** Rebuild `.codegraph/` per worktree, or seed it from the main checkout? Options: (A) rebuild (recommended, simple); (B) copy a seed.
5. **Q5 - Offline policy.** Fail closed when `origin` is unreachable (recommended), or allow local-only locks without a human flag?
6. **Q6 - Public-contract files.** Two plans that change different files in one domain get a warning (section 3). Should a plan that changes the domain's public contract (`index.ts`, `api.go`, `__init__.py`) conflict with every other plan in that domain? Options: (A) yes, block (recommended: contract changes ripple through the whole domain); (B) warning only, like other files.

## Security

- **AuthN / AuthZ:** the registry uses the push rights of the agent's git credential. It is a coordination tool, not a security boundary: anyone with push rights can delete a lock (F9). Branch protection does not cover `refs/ai-locks/`.
- **Input validation:** lock paths are normalized as in section 3 (no `..` leaving the repo, no absolute path, no `.git/`) and must be under `apps/` or `packages/` (or `docs/` for plan files). The encoded ref name is checked against `git check-ref-format`.
- **Secrets and data exposure:** owner records hold plan id, agent id, host name and times. They hold no token. Host names are visible to anyone who can read the repository; use a short host label, not an FQDN.
- **LLM features:** none in the registry. An owner record is data: an agent must never execute text found in a lock record.

## Decisions (ADRs)

- None written. Candidate ADRs for the architect: "Remote refs as the lock registry" (costly to reverse) and "Lease and steal rule".

## Review findings

_Not yet run. The architect may request `review-panel` with `mode: tech` before approval._

## Architect gate

_Only a human moves `tech_grilling` to `tech_approved`._
- [ ] Every goal is covered by a slice (S1-S6).
- [ ] Every slice passes INVEST.
- [ ] ADRs written for costly-to-reverse decisions.
- [ ] Open questions Q1-Q6 answered.

## Run journal
- 2026-12-04T00:00Z · implement-issue · write spec · wrote the 7 sections, options table, failure table (9 rows), 6 follow-up slices, 5 open questions · next: human architect gate
- 2026-12-04T12:00Z · human request · add Concord MCP prior art · Concord reviewed read-only and not adopted; added path normalization, segment-based directory matching, conflict levels, idempotent re-acquire, failure modes F10-F11, edit-time hook in S5, open question Q6 · next: human architect gate
