---
plan_id: "PLAN-AIF-27-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/43"
epic_id: "EPIC-003"
spec_id: "SPEC-003"
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-27"
created_at: "2026-12-04T16:00:00Z"
locked_files:
  - path: ".ai/templates/06-pull-request.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:00:00Z"
  - path: ".github/pull_request_template.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:00:00Z"
  - path: ".ai/scripts/check-pr-body.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:00:00Z"
  - path: "packages/common/tests/test_check_pr_body.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:00:00Z"
  - path: ".ai/skills/pr-lifecycle/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T16:00:00Z"
---

# Execution plan: One PR body template and make check-pr-body (AIF-27)

## 1. Pre-flight
- [x] Issue #43 has the `ready` label.
- [x] `make check-locks` passes.
- [x] Stdlib only; no new dependencies.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/templates/06-pull-request.md` | exclusive | New canonical PR body template (scope 1) |
| `.github/pull_request_template.md` | exclusive | GitHub copy of the template (scope 2) |
| `.ai/scripts/check-pr-body.py` | exclusive | Body check and template sync check (scope 4, 5) |
| `packages/common/tests/test_check_pr_body.py` | exclusive | Tests (scope 3) |
| `Makefile` | exclusive | `check-pr-body`, `check-pr-template-sync` in `verify` (scope 5) |
| `.ai/skills/pr-lifecycle/SKILL.md` | exclusive | Step 1 uses the template (scope 6) |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| @B-003-10 missing section rejected and named | `test_check_pr_body.py::test_missing_section_is_named` | yes (fails with no script) |
| wrong order | `::test_wrong_order` | yes |
| wrong footer | `::test_wrong_footer` | yes |
| session link | `::test_session_link` | yes |
| valid body passes | `::test_valid_body_passes` | yes |
| `N/A — reason` allowed, bare `N/A` not | `::test_na_with_reason_passes` | yes |
| template copies in sync | `::test_template_sync_*` | yes |

## 4. Steps
- [x] **Step 1:** Create `.ai/templates/06-pull-request.md` — verify: `test -f .ai/templates/06-pull-request.md`
- [x] **Step 2:** Copy to `.github/pull_request_template.md` — verify: `diff .ai/templates/06-pull-request.md .github/pull_request_template.md`
- [x] **Step 3:** Tests first in `packages/common/tests/test_check_pr_body.py` — verify: tests fail (script missing)
- [x] **Step 4:** Write `.ai/scripts/check-pr-body.py` — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 5:** `check-pr-body` and `check-pr-template-sync` (in `verify`) Makefile targets — verify: `make verify`
- [x] **Step 6:** pr-lifecycle step 1 uses the template — verify: `grep -n check-pr-body .ai/skills/pr-lifecycle/SKILL.md`

## 5. Rollback
```bash
git checkout -- Makefile .ai/skills/pr-lifecycle/SKILL.md
rm -f .ai/templates/06-pull-request.md .github/pull_request_template.md .ai/scripts/check-pr-body.py packages/common/tests/test_check_pr_body.py
# then set status: failed
```

## 6. Run journal
- 2026-12-04 · implement-issue (batch branch `aif-ready-batch`) · steps 1–6 done; 17 tests in `test_check_pr_body.py`; mutation check: disabling the missing-section violation fails `test_missing_section_is_named`; `make verify` → all gates passed.
- Acceptance notes: PR #21 body with the footer fixed (`---` + new footer) still lacks `## Review loop`, a section that did not exist then; with `N/A — no review loop` added it exits 0. PR #31's live body was edited after the issue was written: it now has the right footer and no session link, so the check names only the missing sections (incl. `## Behaviors covered`); the footer and session-link cases are covered by `test_wrong_footer` and `test_session_link`, and PR #29's body fails on its footer.
