---
plan_id: "PLAN-AIF-05-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/5"
epic_id: "AIF-05"
spec_id: "AIF-05"
status: "completed"
agent_id: "claude-sonnet-5-5"
created_at: "2026-12-04T10:00:00Z"
locked_files:
  - path: "docs/plans/PLAN-AIF-05-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".ai/agents/README.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".ai/agents/evaluator.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".ai/agents/gatekeeper.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".ai/agents/product-manager.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".ai/agents/qa-engineer.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".ai/agents/senior-engineer.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".ai/agents/sre-healer.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".ai/agents/staff-architect.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".claude/agents/evaluator.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".claude/agents/gatekeeper.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".claude/agents/product-manager.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".claude/agents/qa-engineer.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".claude/agents/senior-engineer.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".claude/agents/sre-healer.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".claude/agents/staff-architect.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: ".ai/scripts/check-agent-docs.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: "packages/common/tests/test_check_agent_docs.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T10:00:00Z"
  - path: "AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:50:00Z"
  - path: ".ai/cost-optimization.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:50:00Z"
---

# Execution plan: AIF-05 native skills and subagents

## Reconciliation
The issue was written before the skills moved. On master (after AIF-06 merged):
- The 8 old `0X-*.md` skills are already native `.ai/skills/<name>/SKILL.md` files (17 skills, with frontmatter and checklists). Names differ from the issue table (for example `discovery`, `tech-design`, `debug-rca`). Keep the existing names.
- `.claude/skills -> ../.ai/skills` already exists.
- Remaining: convert 7 personas to `.claude/agents/*.md` with `model:`, keep `.ai/agents/README.md`, extend `check-agent-docs.py`.
- Criterion `ls .ai/skills/*/SKILL.md | wc -l` = 9 is outdated; the proof is "every skill folder has a valid SKILL.md" (17).

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] Signatures verified (`BaseAgenticValidator`, `add_violation`, `checked_count`).

## 2. Locks
See `locked_files`. `docs/plans/PLAN-AIF-05-01.md` and the agent files are the only changes, plus the checker and its test.

## 3. Test list
| Acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Every SKILL.md has name = folder, description 1..1024 chars | test_check_agent_docs.py :: skill tests | yes |
| Every `.claude/agents/*.md` has name, description, model | test_check_agent_docs.py :: agent tests | yes |
| `.claude/skills` points to `../.ai/skills` | test_check_agent_docs.py :: symlink test | yes |

## 4. Steps
- [x] **Step 1:** Add failing tests for skills, agents and the symlink — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 2:** Extend `check-agent-docs.py` — verify: same command
- [x] **Step 3:** Move personas to `.claude/agents/` with frontmatter; keep `.ai/agents/README.md` — verify: `grep -L "^model:" .claude/agents/*.md`
- [x] **Step 4:** Fix references, run `make index-context` — verify: `make verify`

## 5. Rollback
```bash
git stash
make clean
# then set status: failed
```

## Run journal
- 2026-12-04T10:00Z · implement-issue · plan · reconciled scope against base aif-06 · next: failing tests
- 2026-12-04T10:40Z · implement-issue · done · checker + 7 subagents moved; all gates except pre-existing ruff lint pass · next: PR
- 2026-12-04T13:10Z · implement-issue · review · PR 29 review: quoted/block-scalar/BOM frontmatter, agent model and name checks, implementation subagents to sonnet · next: failing tests
- 2026-12-04T13:25Z · implement-issue · done · review fixes green (30 tests); senior-engineer and qa-engineer on sonnet · next: push
- 2026-12-04T13:50Z · implement-issue · done · user clarified: the Sonnet floor applies only to unsupervised nightly runs; senior-engineer and qa-engineer back on haiku; AGENTS.md and cost-optimization 03/04 back to Small (undoes the AIF-04 misreading) · next: push
