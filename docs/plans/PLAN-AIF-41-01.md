---
plan_id: "PLAN-AIF-41-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/69"
epic_id: "EPIC-004"
spec_id: "SPEC-004"
status: "completed" # pending | in_progress | completed | failed | rolled_back
agent_id: "claude-opus-worker-aif-41"
created_at: "2026-12-06T03:00:00Z"
last_checkpoint: "2026-12-06T03:40:00Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/scripts/template_sync.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T03:00:00Z"
  - path: ".ai/scripts/template-update.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T03:00:00Z"
  - path: ".ai/template-sync/files.json"
    mode: "exclusive"
    acquired_at: "2026-12-06T03:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-06T03:00:00Z"
  - path: "packages/common/tests/test_template_update_plan.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T03:00:00Z"
  - path: "docs/guide/reference.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T03:00:00Z"
  - path: "CHANGELOG.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T03:00:00Z"
  - path: "docs/plans/PLAN-AIF-41-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T03:00:00Z"
---

# Execution plan: AIF-41 make template-update with a per-file three-way merge plan

## 1. Pre-flight
- [x] Issue #69 has the `ready` label; EPIC-004 `product_approved`, SPEC-004 `tech_approved`, ADR 0006 Accepted.
- [x] AIF-40 (PR #77) is merged, so the branch `aif-41-template-update` starts from `origin/master` (not stacked).
- [x] Read only the issue's "Context to load" and the AIF-40 hand-over note.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/template_sync.py` | exclusive | `plan_file`, `choose_target`, map rule (scope 1–3) |
| `.ai/scripts/template-update.py`, `Makefile` | exclusive | the dry-run shell and target (scope 4) |
| `.ai/template-sync/files.json` | exclusive | map the new script and test as shared |
| `packages/common/tests/test_template_update_plan.py` | exclusive | tests |
| `docs/guide/reference.md`, `CHANGELOG.md` | exclusive | scope 5 |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) |
|---|---|
| 12 rows of `plan_file`, exec bit, CRLF | test_template_update_plan.py :: PlanFileTest |
| `choose_target`: highest semver above recorded; none; recorded missing | test_template_update_plan.py :: ChooseTargetTest |
| map rule: target map only; shared→starter and new starter → needs manual change | test_template_update_plan.py :: MapRuleTest |
| @B-004-12 up to date with v0.2.0 although 5 commits follow the tag | test_template_update_plan.py :: DryRunTest::test_up_to_date |
| @B-004-13 starter file changed on both sides is not in the plan | DryRunTest::test_dry_run_plan |
| @B-004-14 local "Max 3" + new final step → merged holds both | DryRunTest::test_dry_run_plan, PlanFileTest (real git merge-file) |
| @B-004-16 same-line change → conflict with markers; template delete of a changed file → conflict, local kept | PlanFileTest, DryRunTest |
| @B-004-17 template delete of an unchanged file → delete | PlanFileTest, DryRunTest |
| `make verify` exit 0 | command |

## 4. Steps
- [x] **Step 1:** `plan_file` per the 12-row table with injected `merge3` — verify: `python3 -m pytest packages/common/tests/test_template_update_plan.py -q`
- [x] **Step 2:** `choose_target`
- [x] **Step 3:** map rule
- [x] **Step 4:** `.ai/scripts/template-update.py` + `make template-update DRY_RUN=1`
- [x] **Step 5:** reference.md + CHANGELOG line

## 5. Rollback
```bash
git checkout origin/master -- <locked paths>
```

## Run journal
- 2026-12-06T03:00Z · implement-issue · plan · branch aif-41-template-update from origin/master (AIF-40 merged as #77). · next: plan_file tests
- 2026-12-06T03:40Z · implement-issue · steps 1–5 · test_template_update_plan.py red (no template-update.py: collection error, also against origin/master code), then 29 passed. mypy needed the dynamic-module return annotations removed. make verify exit 0. One PR: ~330 lines of code, 320 of tests. Release-notes reading (B-004-15) is left for the proposal slice. · next: PR, human review
