---
plan_id: "PLAN-AIF-39-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/67"
epic_id: "EPIC-004"
spec_id: "SPEC-004"
status: "completed" # pending | in_progress | completed | failed | rolled_back
agent_id: "claude-opus-worker-aif-39"
created_at: "2026-12-05T22:30:00Z"
last_checkpoint: "2026-12-05T23:30:00Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/scripts/template_sync.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T22:30:00Z"
  - path: ".ai/scripts/onboard.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T22:30:00Z"
  - path: ".ai/template-sync/files.json"
    mode: "exclusive"
    acquired_at: "2026-12-05T22:30:00Z"
  - path: "packages/common/tests/test_onboard.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T22:30:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-05T22:30:00Z"
  - path: "docs/guide/reference.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T22:30:00Z"
  - path: "CHANGELOG.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T22:30:00Z"
  - path: "docs/adr/README.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T22:50:00Z"
  - path: "docs/plans/PLAN-AIF-39-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T22:30:00Z"
---

# Execution plan: AIF-39 make onboard with guards, preview and template clean-up

## 1. Pre-flight
- [x] Issue #67 has the `ready` label; EPIC-004 `product_approved`, SPEC-004 `tech_approved`.
- [x] Branch `aif-39-onboard` from `origin/master` in this worktree (no second worktree).
- [x] Signatures verified: `template_sync.parse_file_map`, `parse_project`, `resolve_path`, regexes `NAME_RE`, `OWNER_RE`, `PREFIX_RE`, `DESCRIPTION_MAX`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/template_sync.py` | exclusive | `plan_onboarding`, `validate_answers`, `onboarded_project` (scope 1, 2, 4) |
| `.ai/scripts/onboard.py`, `Makefile` | exclusive | the `onboard` shell and target (scope 3, 5) |
| `packages/common/tests/test_onboard.py` | exclusive | tests for every acceptance behavior |
| `.ai/template-sync/files.json` | exclusive | map the 2 new files as shared |
| `docs/guide/reference.md`, `CHANGELOG.md` | exclusive | scope 6 |
| `docs/adr/README.md` | exclusive | `docs/adr/` was the only history folder without a README.md, so @B-004-4 ("each history folder holds only README.md") could not hold |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) |
|---|---|
| plan deletes example + history except folder README.md, rewrite empty, reset list | test_onboard.py :: PlanOnboardingTest |
| answers validated with the spec regexes; missing → "<field> is required" | test_onboard.py :: ValidateAnswersTest |
| @B-004-4 example domains gone, kept domains remain, history folders hold only README.md | test_onboard.py :: OnboardCopyTest::test_apply_removes_examples_and_history |
| @B-004-5 PREVIEW=1 lists every file to delete, `git status --porcelain` empty | test_onboard.py :: OnboardCopyTest::test_preview_changes_nothing |
| @B-004-7 no NAME, no terminal → exit 1 "name is required", no change | test_onboard.py :: OnboardCopyTest::test_missing_name_without_terminal |
| @B-004-9 second run → "already onboarded", owner files kept, no change | test_onboard.py :: OnboardCopyTest::test_second_run_keeps_owner_work |
| @B-004-10 1 uncommitted change → exit 1, commit or discard, no change | test_onboard.py :: OnboardCopyTest::test_dirty_tree_refused |
| failure after apply starts prints the undo command | test_onboard.py :: ApplyFailureTest |
| `make verify` exit 0 | command |

## 4. Steps
- [x] **Step 1:** pure `plan_onboarding` — verify: `python3 -m pytest packages/common/tests/test_onboard.py -q`
- [x] **Step 2:** answer validation
- [x] **Step 3:** `.ai/scripts/onboard.py` + `make onboard`
- [x] **Step 4:** write `template` and the new identity on apply
- [x] **Step 5:** undo hint on failure after apply started
- [x] **Step 6:** reference.md + CHANGELOG line

## 5. Rollback
```bash
git checkout origin/master -- <locked paths>
```

## Run journal
- 2026-12-05T22:30:00Z · implement-issue · plan · branch aif-39-onboard from origin/master in this worktree. · next: tests
- 2026-12-05T23:30Z · implement-issue · steps 1–6 · test_onboard.py red (no onboard.py; then 6/6 end-to-end tests fail against a no-op stub) and green (14 passed). Fixture copies the repo instead of `git clone` because a background auto-gc repacked objects mid-clone; gc is off in the fixture. Added docs/adr/README.md: the only history folder without one. Generated reset files (INDEX.json, MAP.md, expected.json) are left for the post-apply steps of the next slice; onboarding prints the refresh command. · next: verify, PR
- 2026-12-05T23:45Z · implement-issue · finish · make verify exit 0; one PR (no split: ~280 lines of code, the rest is tests, plan and docs). Locks released after the PR opened. · next: human review
