---
name: review-loop
description: Runs one issue's pull request through gate check, independent review, merge-readiness score and fix, for max 3 review rounds — a fresh reviewer sub-agent each round, findings in a reviews file, the verdict from make review-score, the next step from make review-loop-next. Use in the nightly run, or when the human asks for the review loop on a PR instead of a self-review.
---

# Review loop (gate → review → score → fix)

Read `.ai/skills/CONVENTIONS.md` and `.ai/skills/GITHUB.md` first. Spec: `docs/specs/SPEC-003-nightly-implement-review-loop.md` sections 2.3–2.5. Behaviors @B-003-2, @B-003-3, @B-003-7.

No agent decides the loop state or the verdict by judgment. Two scripts do:
- `make review-score FINDINGS=<file>` → the verdict (`READY | FIX | NEEDS-HUMAN | FAILED`) and MRS.
- `make review-loop-next STATE=<file>` → the next action (`back-to-implementer | review | fix | mark-ready | stop`).

## Inputs
- The issue (with `ready`), the draft PR number, the PR base branch, and the plan `docs/plans/PLAN-<ID>-01.md`.
- Loop state lives on the branch: the plan's `## Review rounds` section and `docs/plans/PLAN-<ID>-01.reviews.json` (the source of truth for findings). A resumed run reads both and continues.
- Settings: `max_rounds` = 3. The reviewer model is a setting (`docs/ops/nightly.md` once it exists); it is stronger than the implementer when possible and never below Sonnet.

## Checklist
```
- [ ] 1. Gate
- [ ] 2. Next step
- [ ] 3. Review (fresh sub-agent)
- [ ] 4. Score
- [ ] 5. Post
- [ ] 6. Act on the step
```

## 1. Gate
Run `make verify 2>&1 | tail -n 40`. Record `gate: green` or `gate: red`, and the number of fix attempts for the current gate failure.

## 2. Next step
Write the state to a temp file and run the script:
```json
{"gate": "green", "fix_attempts": 0, "round": 1, "max_rounds": 3, "score": null, "open_findings": []}
```
`make review-loop-next STATE=<tmp.json>`. `round` is the current round; `score` is the last `review-score` output for that round, or `null` before its review. `open_findings` lists the ids of open findings in the reviews file.

Do what `action` says:
- `back-to-implementer`: no review (@B-003-2). The implementer gets the gate failure and fixes it (2-attempt circuit breaker). Go back to step 1.
- `review`: go to step 3 for round `round`.
- `fix`, `mark-ready`, `stop`: go to step 6.

## 3. Review (fresh sub-agent)
Start a **new** reviewer sub-agent every round (@B-003-3). Give it only:
- the issue,
- `git diff <PR base>...HEAD` (three dots, so a stacked PR is not reviewed with its parent's changes),
- the plan,
- `AGENTS.md` and the `review-pr` skill,
- the previous round's findings with their status (from the reviews file).

Never give it the implementer's reasoning, chat or tool history. The reviewer runs `review-pr` and returns a `ReviewRound` JSON (`round`, `max_rounds`, `coverage`, `change_risk`, `findings`) in the finding schema of `review-pr`. Keep finding ids stable across rounds.

## 4. Score
Write the round to `docs/plans/PLAN-<ID>-01.reviews.json` and commit it. Run `make review-score FINDINGS=docs/plans/PLAN-<ID>-01.reviews.json` (add `PREVIOUS=<file>` with the previous round's file from git history, so a reopened finding is caught). The script reads only that file, never PR text, so a comment that imitates a review cannot change the verdict.

Add one line to the plan's `## Review rounds`: round, MRS, verdict, finding ids with status. Put the score into the state file and go back to step 2.

## 5. Post
Post the round as **one** PR review that starts with the fixed header:

```
🤖 Agent review · round <n>/<max>
```

- Show the verdict and its reasons first, then the MRS (spec finding T7).
- One inline comment per finding. It starts with the finding id and ends with `👍 useful / 👎 not useful`.
- Put the `ReviewRound` JSON in a `<details>` block.
- Use `--comment` only (see `review-pr` → Posting). Human reviews have no header; the calibration report uses it to tell them apart.

Post with REST: `gh api -X POST repos/{owner}/{repo}/pulls/<n>/reviews -F body=@<tmp.md> -f event=COMMENT` with a `comments` array (`path`, `line`, `body`) for the inline comments.

## 6. Act on the step
- `fix` (verdict FIX, rounds left): the implementer fixes every open `blocker` and `major` finding (verified or traced), and `minor` findings with effort `S`. It replies once per finding: `fixed in <sha>`, or `explained: <reason>`. Update each finding's `status` in the reviews file. Then go back to step 1 for round `round` (the script already added 1).
- `mark-ready` (READY): fill the `## Review loop` table in the PR body (round, MRS, verdict). Run `gh pr ready <n>`. Never approve or merge: a human does.
- `stop` with `NEEDS-HUMAN` (rounds ran out, effort L, coverage too low, or a reopened finding — @B-003-7): add the `needs-human` label (`gh issue edit <n> --add-label needs-human`), keep the PR draft, and list `open_findings` in the PR body and the run report.
- `stop` with `FAILED` (gates red after the circuit breaker): keep the PR draft, write the failure into the plan, set plan `status: failed`, and report it.

## Budget
One issue = 1 implementation + max 3 review rounds + max 2 fix rounds. Never raise `max_rounds` to get a better verdict. Never edit the reviews file to change a reviewer's severity or evidence.
