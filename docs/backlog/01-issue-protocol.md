## Goal
Make every future issue executable by a small model with zero extra context: a GitHub issue form that forces the needed fields, and one skill (`implement-issue`) that tells any agent exactly how to go from issue → branch → plan → code → verified PR.

## Why
- The repo's SDLC (Epic → Spec → Plan) is designed for agent sessions, but there is no bridge from a GitHub issue to that flow. Simple agents improvise (crawl the repo, skip the lock step, open PRs without proof).
- Codegraph's skills (`.claude/skills/agent-eval/SKILL.md`) show the pattern that works for weaker models: YAML frontmatter with a precise `description` (so the agent auto-loads it), a copy-able checklist, numbered steps with the exact command per step, and an explicit "report" step.

## Context to load
- `AGENTS.md` (sections 4 and 7 only)
- `.ai/skills/03-development-execution.md`
- `.ai/templates/03-execution-plan.md`

## Scope
1. Create `.github/ISSUE_TEMPLATE/agent-task.yml` (content below).
2. Create `.github/ISSUE_TEMPLATE/config.yml` with `blank_issues_enabled: true`.
3. Create `.ai/skills/implement-issue/SKILL.md` (content below).
4. Add one line to `AGENTS.md` section 3, under the table: ``> Implementing a GitHub issue? Load `.ai/skills/implement-issue/SKILL.md` first.``

## Out of scope
- Converting the other skills (that is AIF-05). Changing the Makefile (AIF-02).

## File contents

### `.github/ISSUE_TEMPLATE/agent-task.yml`
~~~yaml
name: Agent task
description: A self-contained task an AI agent can implement end-to-end.
title: "AIF-XX: "
labels: ["ai-first"]
body:
  - type: textarea
    id: goal
    attributes: { label: Goal, description: One or two sentences. What is true when this is done? }
    validations: { required: true }
  - type: textarea
    id: why
    attributes: { label: Why, description: Evidence (file paths, line numbers, measurements). }
    validations: { required: true }
  - type: textarea
    id: context
    attributes: { label: Context to load, description: The ONLY files the agent should read. Bullet list of paths. }
    validations: { required: true }
  - type: textarea
    id: scope
    attributes: { label: Scope, description: Numbered implementation steps. Each step names files and the command that verifies it. }
    validations: { required: true }
  - type: textarea
    id: out_of_scope
    attributes: { label: Out of scope }
  - type: textarea
    id: acceptance
    attributes: { label: Acceptance criteria, description: Checklist. Each item must be provable by a command and its expected output. }
    validations: { required: true }
  - type: dropdown
    id: tier
    attributes: { label: Suggested model tier, options: [small, mid, frontier] }
~~~

### `.ai/skills/implement-issue/SKILL.md`
~~~markdown
---
name: implement-issue
description: Implement a GitHub issue of this repo end-to-end (branch, execution plan with file locks, code, verification, PR). Use whenever asked to implement, fix, do, or work on an issue, an "AIF-XX" task, or a GitHub issue number.
---

# Implement a GitHub issue

The issue is the approved Epic + Spec when it has the `ready` label. Without `ready`, stop and ask the human.

Copy this checklist and tick it as you go:
```
- [ ] 1. Read the issue
- [ ] 2. Branch
- [ ] 3. Plan + locks
- [ ] 4. Implement step by step
- [ ] 5. Verify every acceptance criterion
- [ ] 6. Release locks, commit, PR
```

**1. Read the issue.** `gh issue view <N> --comments`. Note the ID (e.g. `AIF-07`), the "Context to load" list, the steps and the acceptance criteria. Read ONLY the listed files. If a needed file is missing, use `make search-context INTENT="<what you need>"` before any `grep`/`find`.

**2. Branch.** `git switch master && git pull --ff-only && git switch -c <id-lowercase>-<slug>` (e.g. `aif-07-router-hygiene`).

**3. Plan + locks.** Copy `.ai/templates/03-execution-plan.md` to `docs/plans/PLAN-<ID>-01.md`. Fill `plan_id`, `epic_id: <ID>`, `spec_id: <ID>`, `agent_id`, `created_at`, and list every file you will create or modify in `locked_files`. Set `status: in_progress`. Run `make check-locks`. On a conflict: STOP and comment on the issue.

**4. Implement.** One issue step at a time. After each step run its verification command with bounded output: `<cmd> 2>&1 | tail -n 30`. Tick the step in the plan file.
- Max 2 fix attempts per failure. After the 2nd failed attempt: `git stash`, set plan `status: failed`, comment on the issue with the hypothesis, the two attempts and the exact error, and stop.
- Never edit a file that is not in `locked_files`; if you must, add it to the plan first and re-run `make check-locks`.

**5. Verify.** Run every acceptance-criterion command. Also run `make verify` if the target exists. Every criterion must pass; do not weaken a test or a threshold to make it pass.

**6. Finish.** Set plan `status: completed`. Commit with message `<ID>: <one-line summary>`. Push and open a PR:
`gh pr create --title "<ID>: <summary>" --body-file <tmpfile>` where the body contains `Closes #<N>`, the acceptance checklist with the command and last lines of output proving each item, and a "Follow-ups" list of anything noticed but out of scope.
~~~

## Acceptance criteria
- [ ] `test -f .github/ISSUE_TEMPLATE/agent-task.yml && python3 -c "import yaml,sys;yaml.safe_load(open('.github/ISSUE_TEMPLATE/agent-task.yml'))"` exits 0 (install PyYAML locally if missing; do not add it to any package).
- [ ] `head -4 .ai/skills/implement-issue/SKILL.md` shows the frontmatter with `name: implement-issue` and a `description:` line.
- [ ] `grep -n "implement-issue" AGENTS.md` returns the new pointer line.
- [ ] No other files changed: `git diff --stat master` lists only the four files above plus `docs/plans/PLAN-AIF-01-01.md`.

## Suggested model tier
mid (Sonnet-class). ~20 minutes.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-01-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-01-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-01: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
