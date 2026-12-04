---
plan_id: "PLAN-AIF-32-01"
issue: "#50"
epic_id: "EPIC-003"
spec_id: "SPEC-003"
status: "in_progress"
agent_id: "claude-opus-5-5-fork-aif-32"
created_at: "2026-12-04T18:21:06Z"
last_checkpoint: ""
resume_count: 0
fix_attempts: 0
locked_files:
  - path: "packages/common/tests/test_review_calibration.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:21:06Z"
  - path: ".ai/scripts/review-calibration.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:21:06Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:21:06Z"
  - path: "docs/evals/README.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:21:06Z"
  - path: "docs/evals/"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:21:06Z"
  - path: "docs/plans/PLAN-AIF-32-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T18:21:06Z"
---

# Execution plan: make review-calibration (AIF-32)

## 1. Pre-flight
- [x] Issue #50 has the `ready` label.
- [x] `make check-locks` passes.
- [x] `Finding` fields read from `.ai/scripts/review-score.py` (AIF-28, on this branch).

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/common/tests/test_review_calibration.py` | exclusive | new tests (scope 1) |
| `.ai/scripts/review-calibration.py` | exclusive | new script (scope 2, 3) |
| `Makefile` | exclusive | `review-calibration` target (scope 4) |
| `docs/evals/README.md` | exclusive | report list (scope 5) |
| `docs/evals/` | exclusive | generated `EVAL-<date>-review-loop.md` (acceptance 4) |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| 👎 counts as not useful, 👍 as useful | test_review_calibration.py :: test_reactions_mark_useful_and_not_useful | yes |
| 4 marked `correctness` (1 👎) → 25%, flagged | test_review_calibration.py :: test_correctness_25_percent_is_flagged | yes |
| 2 unmarked → "2 unmarked", not in any rate | test_review_calibration.py :: test_unmarked_findings_are_counted_and_excluded | yes |
| Rates by category and by evidence | test_review_calibration.py :: test_rates_grouped_by_evidence | yes |
| Maintainer comment without header after ready → escaped | test_review_calibration.py :: test_escaped_finding_* | yes |
| Rounds per PR from review headers | test_review_calibration.py :: test_rounds_per_pr_from_headers | yes |
| Category > 20% flagged, = 20% not | test_review_calibration.py :: test_flag_threshold_is_strictly_above_20 | yes |
| Real repo run | `make review-calibration` | n/a |

## 4. Steps
- [ ] **Step 1:** tests first — verify: tests fail (script missing)
- [ ] **Step 2:** `.ai/scripts/review-calibration.py` with injected reads — verify: `make test-domain DOMAIN=packages/common`
- [ ] **Step 3:** report writer — verify: tests
- [ ] **Step 4:** Makefile target — verify: `make help | grep review-calibration`
- [ ] **Step 5:** evals README — verify: `grep -n review-loop docs/evals/README.md`

## 5. Rollback
```bash
git checkout -- Makefile docs/evals/README.md && rm -f .ai/scripts/review-calibration.py packages/common/tests/test_review_calibration.py
```

## Run journal
