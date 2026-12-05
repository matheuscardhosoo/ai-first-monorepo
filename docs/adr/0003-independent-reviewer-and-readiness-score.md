# ADR 0003: Independent reviewer and evidence-based merge-readiness score

## Status
Proposed (2026-12-04). Source: `docs/specs/SPEC-003-nightly-implement-review-loop.md` sections 2.2–2.6, slice S2 (AIF-28).

## Context
The nightly run implements issues without a human watching. Today the review verdict is free judgment (`.ai/skills/review-pr/SKILL.md`, "Verdict"). Two runs on the same diff can disagree, and a self-rated confidence number is not reproducible: LLM self-rated confidence is often overconfident (Xiong et al., ICLR 2024). The implement–review loop (slice S4) needs a verdict it can act on without a person: fix, mark ready, or stop for a human.

## Options considered
- **A. Self-review by the implementer, free verdict.** Cheapest. The implementer reviews its own reasoning and misses the same things twice. Not reproducible.
- **B. Independent reviewer, free verdict.** Fresh context helps, but the verdict still depends on wording and mood of the model.
- **C. Independent reviewer + structured findings + fixed scoring rules — selected.** The reviewer only classifies each finding by anchored fields. A stdlib script (`make review-score`) does the arithmetic and picks the verdict.

## Decision
1. **Independent reviewer.** A new sub-agent every round, on a model stronger than the implementer and never below Sonnet. It gets the issue, the diff against the PR base, the plan, `AGENTS.md`, `review-pr` and the previous round's findings with their status. It does not get the implementer's reasoning.
2. **Evidence-based confidence.** Confidence comes from what the reviewer did, not from a self-rated number: `verified` (ran a command, output attached) 1.0, `traced` (file:line path and a concrete input) 0.7, `suspected` (pattern only) 0.3. A suspected blocker or major is a question to the maintainer and never blocks.
3. **Weights.** Severity, by anchor: blocker 25, major 8, minor 2, nit 0. Fix effort S / M are fixed in the loop; L leaves the loop (NEEDS-HUMAN).
4. **Calculation.** Only open findings with evidence other than `suspected` count. `MRS = max(0, 100 − Σ severity × evidence)`. `review_coverage = checked items / total items` (8 `review-pr` items + acceptance re-run + full diff read).
5. **Thresholds by change risk** (Kamei et al., TSE 2013): low (≤ 200 changed lines, 1 domain, not sensitive) 80; medium 85; high (security, auth, public contract, gates/CI, or > 600 lines) 90 plus `review-panel` mode code.
6. **Verdict, first match wins:** FAILED (`make verify` red after the circuit breaker) → NEEDS-HUMAN (coverage < 0.8, an open blocker/major with effort L, last round with blocking findings, or a finding fixed earlier is open again) → FIX (any open verified/traced blocker or major) → READY if MRS ≥ threshold, else FIX.
7. **Inputs are files.** The script reads `docs/plans/PLAN-<ID>-01.reviews.json` on the branch, never PR text, so a comment that imitates a review cannot change the verdict.
8. **Calibration rule.** All weights and thresholds are estimates. They live as constants at the top of `.ai/scripts/review-score.py`. Change them only by a new ADR, after calibration: if a category's not-useful rate (maintainer 👍/👎 reactions, `make review-calibration`) is above 20% for 2 weeks, an ADR changes its weights or the reviewer rules.

## Consequences
- Positive: the same findings always give the same verdict; the loop can act unattended; disagreements move from "the model felt" to "which anchor applies".
- Positive: weights are visible, testable (`packages/common/tests/test_review_score.py`) and versioned.
- Negative: a stronger reviewer model spends the shared budget faster. Mitigated by the budget rules in SPEC-003 2.4.
- Negative: one number can look more exact than it is. Reports show the verdict and reasons first, MRS second.
- Risk: a reviewer can still mislabel evidence. Calibration (2.6) measures it per evidence level.
