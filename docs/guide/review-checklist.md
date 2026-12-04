---
title: Reviewer's checklist
nav_order: 5
---

# Reviewer's checklist

Use this page when you review the whole repository: after a break, before a release, or once a month. Work from top to bottom. Each item says what to look at and which command proves it. Plan about 30 minutes.

## 1. Is it green?

- [ ] `make verify` passes on a fresh `master`.
- [ ] The last CI run on `master` is green: `gh run list --branch master --limit 5`.
- [ ] No pull request is open for more than 7 days without a comment: `gh pr list --state open`.

## 2. Is the process being followed?

- [ ] No plan is stuck in `in_progress` for work that is finished or abandoned. Stuck plans hold locks and block other agents.
  ```bash
  grep -l 'status: "in_progress"' docs/plans/PLAN-*.md
  ```
- [ ] Every merged PR since your last review names an issue, Epic or Spec in its title or body.
- [ ] No Epic was marked `product_approved`, and no Spec `tech_approved`, by anyone but you. Look at the `*_approved_by` fields.
- [ ] Every issue with the `ready` label is one you labelled: `gh issue list --label ready`.
- [ ] Every new plan has a run journal that ends with a clear next step or "done".

See the [Project status](status.md) page for the current list of Epics, Specs and plans.

## 3. Are the rules still small and in one place?

- [ ] The root `AGENTS.md` is under its 5,000-byte budget, with room to spare. `make check-context-budget` prints the sizes.
- [ ] `CLAUDE.md` and `GEMINI.md` still only import `AGENTS.md` (`make check-agent-docs`).
- [ ] No rule appears in two places with different words. When it does, keep one and link to it.
- [ ] Each lesson in `docs/knowledge/lessons-learned.md` names the check or rule that enforces it. A lesson nobody enforces will be forgotten.

## 4. Do agents find the right rules?

- [ ] `make eval` scores are the same as or better than last time.
- [ ] `make search-context INTENT="<a task you plan next>"` returns the domain you expect at the top.
- [ ] `MAP.md` lists every domain, and none that were deleted.

## 5. Are the boundaries clean?

- [ ] `make check-boundaries` passes.
- [ ] New packages have a public contract file and an `AGENTS.md`.
- [ ] No package grew a dependency on another package that its `AGENTS.md` does not mention.

## 6. Is the guide true?

- [ ] `make check-docs` passes. It proves the names and links. It cannot prove the meaning.
- [ ] Read [How it works](how-it-works.md) and [Life of a change](lifecycle.md) once. Does each statement still match what agents actually do? Fix what drifted in the same week.
- [ ] Every human-only action in [GITHUB.md](https://github.com/matheuscardhosoo/ai-first-monorepo/blob/master/.ai/skills/GITHUB.md) is still what you want agents to leave to you.

## 7. Known gaps to keep an eye on

These are true today. Remove an item when it is fixed.

- [ ] The example domains (`apps/web`, `apps/api-gateway`, `packages/auth`, `packages/database`) contain only rules, no code. They show the shape, not a working product.
- [ ] The CI healer workflow (`.github/workflows/agent-ci-healer.yml`) is a placeholder. It only runs by hand and does not call an agent yet.
- [ ] Locks in plan files only protect agents on the same branch. Agents on other branches need `make lock-acquire` to see each other.
- [ ] The night run lives outside the repository until [EPIC-003](../epics/EPIC-003-nightly-implement-review-loop.md) is done.

## After the review

Write down what you found as issues (`write-issue` can draft them), label the urgent ones `ready`, and update the "Known gaps" list above.
