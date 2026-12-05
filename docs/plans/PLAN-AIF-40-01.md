---
plan_id: "PLAN-AIF-40-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/68"
epic_id: "EPIC-004"
spec_id: "SPEC-004"
status: "completed" # pending | in_progress | completed | failed | rolled_back
agent_id: "claude-opus-worker-aif-40"
created_at: "2026-12-06T00:30:00Z"
last_checkpoint: "2026-12-06T02:40:00Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/scripts/template_sync.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: ".ai/scripts/onboard.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: ".ai/scripts/check-template.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: ".ai/template-sync/files.json"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: ".ai/template-sync/evals-shared.json"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: "packages/agent-evals/datasets-product.json"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: "packages/agent-evals/agent_evals/datasets.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: "packages/agent-evals/tests/test_evals.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: "packages/agent-evals/AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: "packages/common/tests/test_template_rewrite.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: "packages/common/tests/test_onboard.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: "packages/common/tests/test_template_map.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: "docs/guide/new-project.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: "README.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: "CHANGELOG.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
  - path: "packages/context-router/tests/test_indexer.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T01:40:00Z"
  - path: "docs/guide/reference.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T02:10:00Z"
  - path: "docs/plans/PLAN-AIF-40-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T00:30:00Z"
---

# Execution plan: AIF-40 set the product identity in onboarding and end with a green verify

## 1. Pre-flight
- [x] Issue #68 has the `ready` label; EPIC-004 `product_approved`, SPEC-004 `tech_approved`.
- [x] Branch `aif-40-identity` from `origin/master` in this worktree (no second worktree).
- [x] Read only the issue's "Context to load", plus the AIF-39 hand-over note and the AIF-39 tests (`test_onboard.py`, `test_template_map.py`) that this slice extends.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/template_sync.py` | exclusive | `rewrite_identity`, the rewrite step of `plan_onboarding`, shared-question check (scope 1–3) |
| `.ai/scripts/onboard.py` | exclusive | apply the rewrite, reset text with the template version, finish steps (scope 2, 4) |
| `.ai/scripts/check-template.py` | exclusive | min 2 shared questions per shared package (scope 3) |
| `.ai/template-sync/files.json` | exclusive | map `evals-shared.json` (shared) and `datasets-product.json` (starter, reset) |
| `.ai/template-sync/evals-shared.json`, `packages/agent-evals/datasets-product.json` | exclusive | new question files (scope 3) |
| `packages/agent-evals/agent_evals/datasets.py`, `tests/test_evals.py`, `AGENTS.md` | exclusive | read both files; dataset-size test per repository kind (scope 3) |
| `packages/common/tests/test_template_rewrite.py`, `test_onboard.py`, `test_template_map.py` | exclusive | tests |
| `docs/guide/new-project.md`, `README.md`, `CHANGELOG.md` | exclusive | scope 6 |
| `docs/guide/reference.md` | exclusive | its `make onboard` line described the old ending (CONVENTIONS: keep the guide true) |
| `packages/context-router/tests/test_indexer.py` | exclusive | 2 tests read the real `packages/auth`, which onboarding deletes, so `make verify` failed in an onboarded copy (scope 5); they now use the existing fixture repo |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) |
|---|---|
| needles and context rules of spec 2.3; pinned `/blob/v<semver>/` links kept | test_template_rewrite.py :: RewriteIdentityTest |
| plan lists shared + starter text files to rewrite | test_onboard.py :: PlanOnboardingTest |
| CHANGELOG reset holds "Started from template <version>" | test_onboard.py :: OnboardCopyTest |
| datasets.py reads both files; shared file has min 2 questions per shared package | test_evals.py, test_template_map.py, `make eval-gate` |
| check-template fails with < 2 shared questions for a shared package | test_template_map.py :: SharedQuestionsTest |
| onboarding runs index-context, eval-accept, verify, then prints host steps | test_onboard.py :: FinishStepsTest |
| @B-004-6 identity rewritten, grep empty, `template.version` | test_onboard.py :: OnboardCopyTest::test_full_onboarding_is_green |
| @B-004-8 no question, `make verify` exit 0 in the copy | test_onboard.py :: OnboardCopyTest::test_full_onboarding_is_green |
| `make check-docs`, `make verify` exit 0 | commands |

## 4. Steps
- [x] **Step 1:** `rewrite_identity(text, pairs)` — verify: `python3 -m pytest packages/common/tests/test_template_rewrite.py -q`
- [x] **Step 2:** rewrite step of the onboarding plan; CHANGELOG reset with "Started from template <version>"
- [x] **Step 3:** split eval questions; `datasets.py` reads both; reset product file; check-template min 2 shared — verify: `make eval-gate`
- [x] **Step 4:** finish with `make index-context`, `make eval-accept`, `make verify`; print host steps
- [x] **Step 5:** copy test: `make onboard` with all 4 values, exit 0, no question
- [x] **Step 6:** rewrite `docs/guide/new-project.md` (< 80 lines), README, CHANGELOG line

## 5. Rollback
```bash
git checkout origin/master -- <locked paths>
```

## Run journal
- 2026-12-06T00:30Z · implement-issue · plan · branch aif-40-identity from origin/master in this worktree. · next: tests for rewrite_identity
- 2026-12-06T02:30Z · implement-issue · steps 1–6 · Red then green per step: rewrite tests (import error → 16 passed), plan/changelog (2 failed → passed), finish steps (5 failed → passed), copy test (failed on missing origin, dropped symlink, lost exec bit, 2 context-router tests reading packages/auth → 19 passed). Added test_indexer.py and reference.md to the locks with reasons. · next: proofs, PR
- 2026-12-06T02:40Z · implement-issue · finish · Onboarded copy with invoice-hub/acme/INV: exit 0, no prompt, grep empty, template.version v0.0.0; check-template exit 2 with 1 common question; new tests fail on origin/master code; make verify exit 0. One PR, not split: the copy test needs every step to be green. · next: human review
