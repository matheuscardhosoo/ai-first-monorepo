---
plan_id: "PLAN-AIF-28-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/44"
epic_id: "EPIC-003"
spec_id: "SPEC-003"
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-28"
created_at: "2026-12-04T16:10:00Z"
locked_files:
  - path: ".ai/scripts/review-score.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:10:00Z"
  - path: "packages/common/tests/test_review_score.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:10:00Z"
  - path: "packages/common/tests/fixtures/round-example.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:10:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:10:00Z"
  - path: ".ai/skills/review-pr/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:10:00Z"
  - path: "docs/adr/0003-independent-reviewer-and-readiness-score.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:10:00Z"
---

# Execution plan: Review finding schema and make review-score (AIF-28)

## 1. Pre-flight
- [x] Issue #44 has the `ready` label.
- [x] `make check-locks` passes.
- [x] Stdlib only; no new dependencies.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/review-score.py` | exclusive | Score script (scope 2) |
| `packages/common/tests/test_review_score.py` | exclusive | Tests (scope 1) |
| `packages/common/tests/fixtures/round-example.json` | exclusive | Spec 2.3 worked example (scope 3) |
| `Makefile` | exclusive | `review-score` target (scope 3) |
| `.ai/skills/review-pr/SKILL.md` | exclusive | Finding fields, coverage list, JSON block, header (scope 4) |
| `docs/adr/0003-independent-reviewer-and-readiness-score.md` | exclusive | ADR (scope 5) |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) |
|---|---|
| Worked example MRS 90.4 → FIX | `test_review_score.py::test_worked_example_fixture` |
| @B-003-4 verified blocker → FIX | `::test_b003_4_verified_blocker_is_fix` |
| @B-003-5 minors only, above threshold → READY | `::test_b003_5_only_minors_is_ready` |
| @B-003-6 suspected blocker does not block, listed as question | `::test_b003_6_suspected_blocker_does_not_block` |
| @B-003-8 fixed in round 1, open in round 2 → NEEDS-HUMAN (id, file+category) | `::test_b003_8_fixed_finding_reopened_*` |
| @B-003-9 effort-L blocker → NEEDS-HUMAN | `::test_b003_9_effort_l_blocker_needs_human` |
| Rule 1 verify red → FAILED | `::test_rule1_verify_failed` |
| Rule 2 coverage < 0.8, last round with blockers | `::test_rule2_*` |
| Rule 4 below threshold → FIX | `::test_rule4_below_threshold_is_fix` |
| Change-risk bands low/medium/high | `::test_band_*` |
| Unknown enum → exit 2 naming the field | `::test_unknown_severity_exits_2_naming_field` |

## 4. Steps
- [x] **Step 1:** Tests first — verify: tests fail (script missing)
- [x] **Step 2:** `.ai/scripts/review-score.py` — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 3:** Makefile `review-score` — verify: `make review-score FINDINGS=packages/common/tests/fixtures/round-example.json`
- [x] **Step 4:** review-pr finding fields — verify: `grep -n evidence_ref .ai/skills/review-pr/SKILL.md`
- [x] **Step 5:** ADR 0003 — verify: `test -f docs/adr/0003-independent-reviewer-and-readiness-score.md`

## 5. Design notes
- Rule 1 (`make verify` red after the circuit breaker) is not part of the `ReviewRound` contract. The script takes it as a flag: `--verify-failed` (Makefile `VERIFY_FAILED=1`).
- Suspected blockers/majors appear in `reasons` as `question: <id> ...`; the `Score` contract has no separate field.
- Missing `status` means `open`.

## 6. Rollback
```bash
git checkout -- Makefile .ai/skills/review-pr/SKILL.md
rm -f .ai/scripts/review-score.py packages/common/tests/test_review_score.py packages/common/tests/fixtures/round-example.json docs/adr/0003-independent-reviewer-and-readiness-score.md
```

## 7. Run journal
- 2026-12-04 · implement-issue (batch branch `aif-ready-batch`) · steps 1–5 done; 30 tests in `test_review_score.py` failed before the script existed and pass now. Mutation check: dropping the `suspected` filter, the reopen rule or the effort-L rule each turns 1–2 tests red. Acceptance: fixture → `"mrs": 90.4`, `"verdict": "FIX"`; unknown severity → exit 2, message names `findings[0].severity`; `make verify` → all gates passed. Locks acquired with `make lock-acquire` and released at the end.
