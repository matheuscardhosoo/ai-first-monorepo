---
plan_id: "PLAN-AIF-30-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/48"
epic_id: "EPIC-003"
spec_id: "SPEC-003"
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-30"
created_at: "2026-12-04T19:00:00Z"
locked_files:
  - path: "packages/common/tests/test_review_loop_next.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: "packages/common/tests/fixtures/loop-gate-red.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: "packages/common/tests/fixtures/loop-gate-red-breaker.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: "packages/common/tests/fixtures/loop-round1-review.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: "packages/common/tests/fixtures/loop-round2-fix.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: "packages/common/tests/fixtures/loop-round3-fix.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: "packages/common/tests/fixtures/loop-ready.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: "packages/common/tests/fixtures/loop-needs-human.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: ".ai/scripts/review-loop-next.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: ".ai/skills/review-loop/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: ".ai/templates/03-execution-plan.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: ".ai/skills/implement-issue/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: "docs/backlog/create-issues.sh"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
  - path: "docs/plans/PLAN-AIF-30-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
---

# Execution plan: Add the review-loop skill and a tested loop-step script

## 1. Pre-flight
- [x] Issue #48 has the `ready` label. Spec SPEC-003 slice S4 is `tech_approved`. Depends on AIF-27 and AIF-28, both on this branch.
- [x] `make check-locks` passes.
- [x] The Score contract is read from `.ai/scripts/review-score.py` (AIF-28): `verdict` in READY | FIX | NEEDS-HUMAN | FAILED.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/common/tests/test_review_loop_next.py` | exclusive | Scope 1: tests |
| `packages/common/tests/fixtures/loop-*.json` (7 files) | exclusive | Scope 1: one state file per case |
| `.ai/scripts/review-loop-next.py` | exclusive | Scope 2: loop-step script |
| `Makefile` | exclusive | Scope 3: `review-loop-next` target (not in `verify`) |
| `.ai/skills/review-loop/SKILL.md` | exclusive | Scope 4: the skill |
| `.ai/templates/03-execution-plan.md` | exclusive | Scope 5: `## Review rounds` |
| `.ai/skills/implement-issue/SKILL.md` | exclusive | Scope 6: step 7 hand-off |
| `docs/backlog/create-issues.sh` | exclusive | Scope 7: `needs-human` label |
| `docs/plans/PLAN-AIF-30-01.md` | exclusive | This plan |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| @B-003-2 gate red → back-to-implementer, no review | `test_review_loop_next.py :: test_b003_2_gate_red_goes_back_to_implementer` | yes |
| gate red after 2 fix attempts → stop FAILED | `:: test_gate_red_after_breaker_stops_failed` | yes |
| @B-003-3 gate green, round 1 → review 1/3 | `:: test_b003_3_gate_green_round1_requests_review` | yes |
| FIX at round < max → fix | `:: test_fix_before_last_round_fixes` | yes |
| @B-003-7 FIX at round = max → stop NEEDS-HUMAN + open ids | `:: test_b003_7_fix_at_last_round_stops_needs_human` | yes |
| READY → mark-ready | `:: test_ready_marks_ready` | yes |
| NEEDS-HUMAN → stop | `:: test_needs_human_stops` | yes |
| `"gate": "maybe"` → exit 2 naming `gate` | `:: test_unknown_gate_exits_2` | — |
| Skill header, check-agent-docs | `grep -c` + `make check-agent-docs` | — |

## 4. Steps
- [x] **Step 1:** tests + fixtures — verify: tests fail (script missing)
- [x] **Step 2:** `.ai/scripts/review-loop-next.py` — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 3:** `review-loop-next` Makefile target — verify: `make review-loop-next STATE=packages/common/tests/fixtures/loop-gate-red.json`
- [x] **Step 4:** `.ai/skills/review-loop/SKILL.md` — verify: `make check-agent-docs`
- [x] **Step 5:** `## Review rounds` in the plan template — verify: `grep -n "## Review rounds" .ai/templates/03-execution-plan.md`
- [x] **Step 6:** `implement-issue` step 7 hand-off — verify: `grep -n review-loop .ai/skills/implement-issue/SKILL.md`
- [x] **Step 7:** `needs-human` label line — verify: `grep -n needs-human docs/backlog/create-issues.sh`

Design notes:
- The Score (AIF-28) has no finding ids. The state file takes an optional `open_findings: string[]` (ids of open findings, written by the orchestrator from `PLAN-<ID>-01.reviews.json`). The script echoes it on `stop`/`fix`.
- `round` in the state is the current round. With `score: null` the action is `review` for that round. With a score, the score belongs to that round; `fix` returns `round + 1` (the next review round).

## 5. Rollback
```bash
git checkout -- <locked paths>
# then set status: failed to release the locks
```

## Review rounds

## Run journal
- 2026-12-04T19:00Z · implement-issue · plan · locks listed · next: tests
- 2026-12-04T19:20Z · implement-issue · steps 1–7 · tests red then green (14 tests); mutations (no gate check, no round cap, wrong review round) turn @B-003-2/3/7 tests red · next: verify
- 2026-12-04T19:30Z · implement-issue · finish · all acceptance commands pass; `make verify` passes; locks released · next: batch PR
