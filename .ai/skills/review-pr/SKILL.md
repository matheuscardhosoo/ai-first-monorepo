---
name: review-pr
description: Reviews a pull request or a local diff against its issue, the locked behaviors, the spec and the architecture standards — scope and locks, tests, security, boundaries, performance — and returns APPROVE-RECOMMENDED or CHANGES-REQUESTED with file:line findings. Use when asked to review a PR, a diff, a branch or a change before merge, and as the self-review step of implement-issue.
---

# Review a PR

Read `.ai/skills/CONVENTIONS.md` and `.ai/skills/GITHUB.md` first. The review **recommends**. A human merges.

## Inputs
A PR number/URL, or a local branch. Get the diff: `gh pr diff <n>` or `git diff master...HEAD`. Get the issue the PR closes, its plan in `docs/plans/`, and the linked spec/epic.

## Checklist
```
- [ ] 1. Gates ran
- [ ] 2. Product alignment
- [ ] 3. Technical alignment
- [ ] 4. Scope and locks
- [ ] 5. Tests
- [ ] 6. Security
- [ ] 7. Performance and reliability
- [ ] 8. Verdict
```

1. **Gates ran.** The PR body shows output for every acceptance item. Re-run them, or check CI. Missing proof = finding.
2. **Product alignment.** The diff delivers the issue goal and the listed behaviors. Nothing more. Flag scope creep.
3. **Technical alignment.** Follows the spec, the ADRs and `architecture-standards` (no `packages/` → `apps/` import, no deep imports, no cycles, typed boundaries). Run `make check-boundaries` if it exists.
4. **Scope and locks.** Every changed file is in the plan's `locked_files`. `git diff --stat` vs the plan.
5. **Tests.** Every behavior and acceptance item has a test (see `test-validation`). Tests fail if the code breaks. No test was weakened or deleted without a written reason.
6. **Security.** No secrets. Input validated at boundaries. Queries parameterized. AuthZ checked where data is read or changed. For LLM features: external text treated as data (LLM01); no lethal trifecta.
7. **Performance and reliability.** No N+1 queries, unbounded loops or unbounded memory. Retries are idempotent. Errors are handled at the boundary.
8. **Verdict.** `APPROVE-RECOMMENDED` (no blocker or major findings) or `CHANGES-REQUESTED`.

## Output format
```markdown
**Verdict:** CHANGES-REQUESTED
| # | Severity | File:line | Finding | Fix |
|---|---|---|---|---|
| 1 | blocker | packages/x/a.py:42 | ... | ... |
```

### Finding fields (SPEC-003 2.2)
Every row is also a JSON finding with these fields:
- `id`: stable across rounds, `<file>:<rule>:<short-hash>`. `file`, `line`.
- `category`: `correctness | security | tests | scope | architecture | reliability | docs`.
- `severity` (pick by anchor, any one):
  - `blocker`: breaks an acceptance item, a gate, a locked behavior or a CONVENTIONS rule; security exposure; data loss.
  - `major`: wrong result on a reachable path; behavior with no test; edit outside `locked_files`.
  - `minor`: maintainability, naming, missing test for an unlikely edge.
  - `nit`: style only.
- `evidence`: what you did, not how sure you feel.
  - `verified`: you ran a command or test that shows the failure.
  - `traced`: you cite the code path (file:line) and a concrete input.
  - `suspected`: pattern match only. A suspected blocker or major is a **question** to the maintainer. It never blocks.
- `evidence_ref`: the command and its output tail, or the file:line path, or `pattern`.
- `fix_effort`: `S` (≤ 20 lines, files already locked), `M` (> 20 lines, files already locked), `L` (new files, design or scope change).
- `summary`, `failure_scenario`, `fix`. `status` (`open | fixed | explained | wont_fix`) is set by the loop in later rounds.

### Coverage list
Report each item with `checked` and one line of `evidence`: the 8 checklist items above, plus `acceptance re-run` and `full diff read`.

### Posting
Put the findings as JSON in a `<details>` block under the table; start the review with `🤖 Agent review · round <n>/<max>` when a loop runs it. The JSON is a `ReviewRound` (`round`, `max_rounds`, `coverage`, `change_risk`, `findings`). `make review-score FINDINGS=<file>` turns it into the verdict; no agent does the arithmetic.

For a PR, post it with `gh pr review <n> --comment --body-file <tmp.md>`. Use `--comment` only: agents act with the human's GitHub login, and GitHub rejects approve or request-changes on your own PR. Do not use `--approve`: approval is a human action.

## Escalate
For a change to security, auth, the data model, or a public contract, also run `review-panel` with `mode: code`.

## Budget
Max 15 findings. Group repeats ("same issue in 4 files").
