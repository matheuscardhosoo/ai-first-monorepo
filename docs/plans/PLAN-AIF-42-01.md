---
plan_id: "PLAN-AIF-42-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/70"
epic_id: "EPIC-004"
spec_id: "SPEC-004"
status: "completed" # pending | in_progress | completed | failed | rolled_back
agent_id: "claude-opus-worker-aif-42"
created_at: "2026-12-06T04:00:00Z"
last_checkpoint: "2026-12-06T05:00:00Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/scripts/template_sync.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: ".ai/scripts/template-update.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: ".ai/scripts/check-pr-body.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: ".ai/template-sync/files.json"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: "packages/common/tests/test_template_update_proposal.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: "packages/common/tests/test_template_update_plan.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: "packages/common/tests/test_check_pr_body.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: "packages/common/tests/test_nightly_queue.py"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: "docs/guide/new-project.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: "docs/guide/reference.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: "CHANGELOG.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
  - path: "docs/plans/PLAN-AIF-42-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-06T04:00:00Z"
---

# Execution plan: AIF-42 open or refresh one template update pull request

## 1. Pre-flight
- [x] Issue #70 has the `ready` label; EPIC-004 `product_approved`, SPEC-004 `tech_approved`, ADR 0006 Accepted.
- [x] AIF-41 (PR #78) is merged; branch `aif-42-template-pr` from `origin/master` in this worktree.
- [x] Read only the issue's "Context to load" and the AIF-41 hand-over note.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/template_sync.py` | exclusive | release notes, `render_body`, CHANGELOG line (scope 1, 2) |
| `.ai/scripts/template-update.py` | exclusive | apply, commit, push, PR (scope 2, 3) |
| `.ai/scripts/check-pr-body.py`, `Makefile` | exclusive | `--branch template/update` (scope 4); `make check-pr-body BRANCH=`, target help text |
| `.ai/template-sync/files.json` | exclusive | map the new test as shared |
| `packages/common/tests/test_template_update_proposal.py` (new), `test_template_update_plan.py`, `test_check_pr_body.py`, `test_nightly_queue.py` | exclusive | tests (the dry-run test of "no apply yet" changes) |
| `docs/guide/new-project.md`, `docs/guide/reference.md`, `CHANGELOG.md` | exclusive | scope 6; reference.md describes `template-update` and `check-pr-body` |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) |
|---|---|
| release notes for versions in (from, to]; "Needs manual change" lines | test_template_update_proposal.py :: ReleaseNotesTest |
| body: first line, sections, conflicts first; passes check-pr-body with the branch | test_template_update_proposal.py :: RenderBodyTest |
| @B-004-11 1 PR for v0.3.0 with shared changes and notes of v0.2.0 and v0.3.0; no history file | test_template_update_proposal.py :: ProposalTest::test_one_proposal_for_the_latest_release |
| @B-004-15 AGENTS.md unchanged and listed under "Needs manual change" | ProposalTest::test_one_proposal_for_the_latest_release |
| @B-004-18 open PR refreshed to v0.3.0, 0 `pr create` calls | ProposalTest::test_new_release_refreshes_the_open_proposal |
| @B-004-19 body passes `check-pr-body.py --branch template/update`; CHANGELOG +1 line | ProposalTest, test_check_pr_body.py :: TemplateReleaseTest |
| @B-004-20 no `pr merge`, no auto-merge | ProposalTest (every test checks the gh double) |
| human commit on the remote branch → exit 1, no push | ProposalTest::test_human_commit_on_the_proposal_stops |
| template/update PR without issue not in the nightly queue | test_nightly_queue.py :: TemplateUpdateTest |
| `make check-docs`, `make verify` exit 0 | commands |

## 4. Steps
- [x] **Step 1:** release notes + `render_body` — verify: `python3 -m pytest packages/common/tests/test_template_update_proposal.py -q`
- [x] **Step 2:** apply on `template/update` with the trailer guard, commit, `--force-with-lease` push
- [x] **Step 3:** find, edit or create the PR through an injected `gh` runner
- [x] **Step 4:** `check-pr-body.py --branch template/update` — verify: `python3 -m pytest packages/common/tests/test_check_pr_body.py -q`
- [x] **Step 5:** nightly-queue test
- [x] **Step 6:** guide "Take template releases", reference.md, CHANGELOG line

## 5. Rollback
```bash
git checkout origin/master -- <locked paths>
```

## Run journal
- 2026-12-06T04:00Z · implement-issue · plan · branch aif-42-template-pr from origin/master (AIF-41 merged as #78). · next: release-notes and body tests
- 2026-12-06T05:00Z · implement-issue · steps 1–6 · Against origin/master code the new tests fail (proposal 13 failed, check-pr-body 4 failed, plan 1 failed); the nightly-queue case passes before and after (the queue reads issues only: a regression guard). After: 95 passed. make verify failed once on check-template (fixture names EPIC-002/SPEC-002 are real template history ids); fix 1 renamed them; make verify exit 0. · next: PR, human cuts v0.1.0
