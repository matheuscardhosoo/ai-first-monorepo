---
plan_id: "PLAN-AIF-31-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/49"
epic_id: "EPIC-003"
spec_id: "SPEC-003"
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-31"
created_at: "2026-12-04T20:00:00Z"
locked_files:
  - path: "packages/common/tests/test_nightly_ops_doc.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T20:00:00Z"
  - path: "docs/ops/nightly.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T20:00:00Z"
  - path: ".ai/skills/nightly-run/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T20:00:00Z"
  - path: ".ai/templates/03-execution-plan.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T20:00:00Z"
  - path: ".ai/skills/GITHUB.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T20:00:00Z"
  - path: ".ai/skills/review-loop/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T20:00:00Z"
  - path: "docs/backlog/29-nightly-queue.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T20:00:00Z"
---

# Execution plan: nightly-run skill and the 120-word scheduled-task instruction

## 1. Pre-flight
- [x] Issue #49 has the `ready` label. Spec SPEC-003 is `tech_approved` (slice S5).
- [x] `make check-locks` passes.
- [x] Dependencies verified: `make nightly-queue` output fields (`issue, id, state, branch, base, order, reason`, states NEW/LIVE/LOOP-OPEN/DONE/FAILED/STALLED/NEEDS-HUMAN) and the `review-loop` skill exist on this branch (AIF-29, AIF-30).

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/common/tests/test_nightly_ops_doc.py` | exclusive | New doc test (@B-003-1, @B-003-12) |
| `docs/ops/nightly.md` | exclusive | New: scheduled-task settings and the short instruction |
| `.ai/skills/nightly-run/SKILL.md` | exclusive | New orchestrator skill |
| `.ai/templates/03-execution-plan.md` | exclusive | Checkpoint fields |
| `.ai/skills/GITHUB.md` | exclusive | "Cloud sandbox (REST only)" section |
| `.ai/skills/review-loop/SKILL.md` | exclusive | Point to `docs/ops/nightly.md` now that it exists (scope step 6: links) |
| `docs/backlog/29-nightly-queue.md` | exclusive | Link to the renamed GITHUB.md section (scope step 6) |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| @B-003-1 max 120 words | test_nightly_ops_doc.py :: test_instruction_has_at_most_120_words | yes |
| @B-003-1 names skill and mode | test_nightly_ops_doc.py :: test_instruction_names_skill_and_mode | yes |
| @B-003-1 never below Sonnet | test_nightly_ops_doc.py :: test_instruction_forbids_models_below_sonnet | yes |
| @B-003-12 queue order taken as is, open loops first | test_nightly_ops_doc.py :: test_skill_takes_queue_order_as_is | yes |
| Skill frontmatter | `make check-agent-docs` | n/a |
| Template checkpoint fields | `grep -n resume_count .ai/templates/03-execution-plan.md` | n/a |
| GITHUB.md section | `grep -n "Cloud sandbox" .ai/skills/GITHUB.md`; `grep -rn "cannot reach GitHub" .ai/ AGENTS.md` → none | n/a |

## 4. Steps
- [x] **Step 1:** tests first — verify: tests fail (files missing)
- [x] **Step 2:** `docs/ops/nightly.md`
- [x] **Step 3:** `.ai/skills/nightly-run/SKILL.md` — verify: `make check-agent-docs`
- [x] **Step 4:** checkpoint fields in the plan template — verify: `grep -n resume_count .ai/templates/03-execution-plan.md`
- [x] **Step 5:** GITHUB.md "Cloud sandbox (REST only)" — verify: `grep -n "Cloud sandbox" .ai/skills/GITHUB.md`
- [x] **Step 6:** update links — verify: `grep -rn "cannot reach GitHub" .ai/ AGENTS.md` → no output

## 5. Rollback
```bash
git checkout -- <locked paths>
# then set status: failed (or rolled_back) to release the locks
```

## Review rounds
<!-- Filled by the review-loop skill. One line per round; a resumed run reads it and continues. -->
| Round | MRS | Verdict | Findings (id: status) |
|---|---|---|---|

## Run journal
- 2026-12-04T20:00Z · implement-issue · plan · locks listed; batch run on branch `aif-ready-batch` (single PR for the ready queue, human request) · next: tests first
- 2026-12-04T20:10Z · implement-issue · step 1 · 8 tests written; 6 failed (files missing), 2 parser tests pass · next: docs
- 2026-12-04T20:25Z · implement-issue · steps 2–3 · `docs/ops/nightly.md` (31-word instruction) and `nightly-run` skill; mutation check: removing the order rule or padding the block to 130 words turns 2 tests red each · next: template, GITHUB.md
- 2026-12-04T20:35Z · implement-issue · steps 4–6 · checkpoint fields, "Cloud sandbox (REST only)" section, links updated (also `review-loop` now points to `docs/ops/nightly.md`) · next: finish
- 2026-12-04T20:40Z · implement-issue · finish · acceptance commands pass, `make verify` passes; the live scheduled task is unchanged (a human replaces its instruction after merge, spec section 7) · next: lock-release
