## Goal
`make review-score FINDINGS=<file>` reads one review round as JSON and prints the merge-readiness score and verdict with fixed rules. An ADR records the weights.

## Why
- Spec: `docs/specs/SPEC-003-nightly-implement-review-loop.md` sections 2.2 and 2.3 (slice S2). Behaviors @B-003-4, @B-003-5, @B-003-6, @B-003-8, @B-003-9.
- Today the verdict is free judgment (`.ai/skills/review-pr/SKILL.md`, "Verdict"). Self-rated confidence is not reproducible.

## Context to load
- `docs/specs/SPEC-003-nightly-implement-review-loop.md` (sections 2.2, 2.3, 2.4 "Posting and state rules")
- `.ai/skills/review-pr/SKILL.md`
- `.ai/scripts/check-context-budget.py` and `packages/common/tests/test_check_context_budget.py` (patterns)
- `docs/adr/0002-hybrid-context-discovery-routing.md` (ADR format)

## Scope
1. Write tests first in `packages/common/tests/test_review_score.py`: one test per verdict rule in spec 2.3, the worked example (MRS 90.4 → FIX), a suspected blocker that does not block, a finding fixed in round 1 and open in round 2 (NEEDS-HUMAN), an effort-L blocker (NEEDS-HUMAN), an unknown enum value (exit 2), each change-risk band. — verify: tests fail.
2. Write `.ai/scripts/review-score.py`. Input: a `ReviewRound` JSON file, plus an optional `--previous <file>`. Output: the `Score` JSON from spec 2.2. Weights and thresholds are constants at the top of the file. Stdlib only. — verify: `make test-domain DOMAIN=packages/common`
3. Add `review-score` to the `Makefile` (`FINDINGS=<file>`, optional `PREVIOUS=<file>`). — verify: `make review-score FINDINGS=packages/common/tests/fixtures/round-example.json`
4. In `.ai/skills/review-pr/SKILL.md`: add the finding fields (category, severity anchors, evidence, evidence_ref, fix_effort), the coverage list, and the rule "Put the findings as JSON in a `<details>` block under the table; start the review with `🤖 Agent review · round <n>/<max>` when a loop runs it." Keep the markdown table. — verify: `grep -n evidence_ref .ai/skills/review-pr/SKILL.md`
5. Write `docs/adr/0003-independent-reviewer-and-readiness-score.md` (status Proposed): independent reviewer, evidence-based confidence, weights, thresholds, calibration rule. — verify: `test -f docs/adr/0003-independent-reviewer-and-readiness-score.md`

## Out of scope
- The loop itself (slice S4) and the calibration report (slice S6).
- Reading findings from PR comments. The script reads only files.

## Acceptance criteria
- [ ] `make review-score FINDINGS=packages/common/tests/fixtures/round-example.json` → JSON with `"mrs": 90.4` and `"verdict": "FIX"`
- [ ] A fixture with an unknown severity → exit 2 and a message naming the field
- [ ] Behaviors @B-003-4, 5, 6, 8, 9 each have a test that fails before and passes after.
- [ ] `make verify` → exit 0

## Suggested model tier
mid — clear rules, test-first; never below Sonnet.
