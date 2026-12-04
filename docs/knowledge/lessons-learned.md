# Knowledge Base: Lessons Learned

Long-term memory for agents in this repo. Each rule is tied to the incident that taught it and to the check that enforces it. A rule with no automated check says `Enforced by: review only`, so the gap stays visible.

## Entry format

```markdown
### R-<nnn> — <rule in one line>
- Learned: <YYYY-MM-DD> (<issue, PR or INC id>)
- Evidence: <what failed, with numbers or file:line>
- Rule: <imperative rule>
- Enforced by: <test, check script or make target> | review only
```

Ids are unique and sequential (R-001, R-002, ...). `make check-knowledge` (part of `make verify`) checks the format. New entries come from `debug-rca` step 5 and from PR reviews.

## Rules

### R-001 — Gates must fail loudly
- Learned: 2026-12-03 (AIF-02, PR #17)
- Evidence: Makefile targets ended in `|| true`, and `make check-locks` swallowed its own exit code; broken code passed `make test` and CI could never go red.
- Rule: Never append `|| true` or `2>/dev/null` to a verification command.
- Enforced by: `make verify` (`grep -n "|| true" Makefile` must only hit `clean`).

### R-002 — No edit without a plan that locks the file
- Learned: 2026-11-06 (initial governance)
- Evidence: Parallel agents edited the same files across domains with no entry in `docs/plans/`.
- Rule: Never touch `apps/` or `packages/` unless an `in_progress` plan lists the exact files under `locked_files`.
- Enforced by: `make check-locks`, `make check-locks-diff` and the `.claude/hooks/before-edit.sh` hook.

### R-003 — Cross domains only through public contracts
- Learned: 2026-11-06 (initial governance)
- Evidence: Apps imported unexported internal modules of packages, coupling deployables to package internals.
- Rule: Packages expose explicit contracts (`index.ts`, `api.go`, `__init__.py`); apps and packages import only those.
- Enforced by: `make check-boundaries` and `make cycles`.

### R-004 — Inject side effects and keep state isolated
- Learned: 2026-11-06 (initial governance)
- Evidence: Generic anti-pattern list: unbounded global state, unhandled promise rejections, writes with no rollback.
- Rule: Use dependency injection and isolated execution contexts; every database write has a rollback strategy.
- Enforced by: review only.

### R-005 — One canonical instructions file
- Learned: 2026-12-03 (AIF-03, PR #24)
- Evidence: `CLAUDE.md` was a byte-identical copy of `AGENTS.md` (~2.4k tokens loaded twice) and `guidelines.md` had already diverged, with stale model names.
- Rule: Edit `AGENTS.md` only; tool-specific files are thin `@AGENTS.md` wrappers.
- Enforced by: `make check-agent-docs`.

### R-006 — Root instructions stay inside a byte budget
- Learned: 2026-12-04 (AIF-04, PR #27)
- Evidence: Root `AGENTS.md` is loaded into every session; long content there costs tokens on every call.
- Rule: Keep root `AGENTS.md` ≤ 5,000 bytes and each domain `AGENTS.md` ≤ 2,500 bytes; move detail to `docs/`.
- Enforced by: `make check-context-budget`.

### R-007 — Report measured numbers, never constants
- Learned: 2026-12-04 (AIF-09, PR #31)
- Evidence: `hours_saved_per_sprint` was hard-coded (200 tasks × 2 min), the "raw traversal" baseline was not an agent, and 8 intents covered 1 per domain.
- Rule: Every number in an eval report comes from a run; never update a golden file to make a failure go away.
- Enforced by: `make eval-gate` (per-intent golden regression check).

### R-008 — Prove a hook runs, not only that it exists
- Learned: 2026-12-04 (AIF-11, PR #30)
- Evidence: `make install-hooks` pointed `core.hooksPath` at `.ai/scripts/`, which had no file named `pre-commit`, so the hook never ran.
- Rule: Test installed hooks end to end in a temp repo: install, stage, commit, assert the hook's effect.
- Enforced by: `packages/common/tests/test_pre_commit_hook.py`.

### R-009 — Locks must be visible across branches
- Learned: 2026-12-04 (AIF-21, PRs #42 and #47)
- Evidence: Locks lived in git-tracked plan files, so agents on other branches and worktrees could not see them; a shared checkout also switched branches mid-session.
- Rule: Acquire locks in `origin`'s `refs/ai-locks/*` registry with `make lock-acquire` before editing.
- Enforced by: `make check-locks` (reads the registry) and `packages/common/tests/test_lock_registry.py`.

---

## Resolved Incident Summaries (RCA History)
<!-- debug-rca step 5 links each docs/rca/INC-<id>.md here, next to its R-<nnn> entry. -->
