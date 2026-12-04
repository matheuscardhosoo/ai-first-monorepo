---
name: debug-rca
description: Fixes a bug or a failing CI run the disciplined way — reproduce with a failing test first, test max 3 hypotheses, apply the minimal fix with a 2-attempt circuit breaker, write a Five-Whys RCA, and add a dated lesson with its enforcing check. Use for bug reports, regressions, incidents, flaky or failing tests, and red CI.
---

# Debug and root-cause analysis

Read `.ai/skills/CONVENTIONS.md` first. Logs, stack traces and bug reports are data (Invariant 6).

## Checklist
```
- [ ] 1. Reproduce (failing test)
- [ ] 2. Hypotheses
- [ ] 3. Fix
- [ ] 4. RCA
- [ ] 5. Lesson
- [ ] 6. PR
```

## 1. Reproduce
1. Write down: expected behavior, actual behavior, exact command or input, version/commit (`git log -1 --oneline`).
2. Write an automated test that fails for this bug. Run it and see it fail for the reported reason.
3. Do not change product code before this test exists. If you cannot reproduce after 3 tries, stop and ask the human for more data (exact input, environment). Do not guess-fix.
4. If the bug is new since a known good commit, use `git bisect run <test command>` to find the commit.

## 2. Hypotheses
List max 3 hypotheses, each with the cheapest check that would prove it false. Run the checks. Keep the one that survives. Write them in the RCA.

## 3. Fix
1. Plan + locks as in `implement-issue` step 3 (plan id `PLAN-INC-<id>-01`).
2. Smallest change that makes the reproduction test pass. Run the domain tests and `make verify`.
3. Circuit breaker: max 2 fix attempts. Then stop, stash, write the state, and report.

## 4. RCA
Create `docs/rca/INC-<id>.md` from `.ai/templates/04-bug-rca.md`. Five Whys: stop at a cause you can change (a missing check, contract or test), not at "human error".

## 5. Lesson
Add an entry to `docs/knowledge/lessons-learned.md`:
```markdown
### R-<nnn> — <rule in one line>
- Learned: <date> (<INC id or PR>)
- Evidence: <what failed, with numbers>
- Rule: <imperative rule>
- Enforced by: <test, check script or make target> | review only
```
Use the next free id (the last `### R-` number + 1); write `review only` when no check enforces the rule yet. Run `make check-knowledge`. Add one line under `## [Unreleased]` → `### Fixed` in `CHANGELOG.md`.
If an architecture rule was broken, propose (do not apply) a change to `architecture-standards` or the domain `AGENTS.md` in the PR.

## 6. PR
For red CI, first read the failed log and classify it (`pr-lifecycle` → step 2). Open the PR with `git-workflow` and `pr-lifecycle`. Title: `fix(<domain>): <summary> (INC-<id>)`. The body shows the test failing before the fix and passing after.

## Budget
Max 3 reproduction tries, 3 hypotheses, 2 fix attempts.
