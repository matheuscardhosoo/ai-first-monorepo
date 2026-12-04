---
plan_id: "PLAN-DOCS-02"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/54"
epic_id: ""
spec_id: ""
status: "completed"
agent_id: "claude-opus-5-5"
created_at: "2026-12-04T19:00:00Z"
locked_files:
  - path: "packages/common/tests/test_check_docs.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:00:00Z"
---

# Execution plan: Fix the 9 review findings on PR 52 (human guide + check-docs)

## Traceability
- Source: the `review-pr-52` code review of PR 52, requested by the maintainer in chat on 2026-12-04.
- PR 52 itself traces to a chat request by the maintainer (PLAN-DOCS-01). No Epic, Spec or `ready` issue exists.
- Rule 11: the maintainer chose to file issue #54 for this work (2026-12-04). It waits for the human `ready` label. PR 52 says `Closes #54`.

## 1. Pre-flight
- [x] Work requested by the maintainer (through the parent session) on 2026-12-04.
- [x] `make check-locks` passes.
- [x] Branch is `docs/human-guide`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/common/tests/test_check_docs.py` | exclusive | New tests for findings 1–4 |

Files outside `apps/` and `packages/` (no lock needed): `.ai/scripts/check-docs.py`, `README.md`, `docs/guide/*.md`.

## 3. Test list
| Finding | Test (file :: name) | Mutation-checked |
|---|---|---|
| 1 docs/ link leaves docs/ | `test_docs_link_outside_docs_fails`, `test_readme_may_link_outside_docs` | yes |
| 2 absolute / escaping / titled / encoded links | `test_absolute_link_fails`, `test_link_escaping_repo_fails`, `test_link_with_title_is_checked`, `test_percent_encoded_link_resolves` | yes (absolute-path test tightened after its mutation survived) |
| 3 make with flags or variables | `test_make_with_variable_before_target`, `test_make_with_flag_before_target`, `test_make_dash_c_is_skipped` | yes |
| 4 Liquid outside status page | `test_liquid_in_docs_fails`, `test_liquid_in_status_page_allowed` | yes |

## 4. Steps
- [x] **Step 1:** Write failing tests — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 2:** Fix `.ai/scripts/check-docs.py` — verify: same
- [x] **Step 3:** Fix guide text (findings 5–8) — verify: `make check-docs`
- [x] **Step 4:** Full gate — verify: `make verify`

## 5. Rollback
```bash
git checkout -- packages/common/tests/test_check_docs.py .ai/scripts/check-docs.py
# then set status: failed (or rolled_back) to release the locks
```

## Run journal
- 2026-12-04T19:00Z · implement · plan · plan written, lock on the test file · next: failing tests
- 2026-12-04T19:20Z · implement · tests · 15 new tests; 9 failed before the fix · next: gate fix
- 2026-12-04T19:30Z · implement · gate · check-docs.py fixed (findings 1-4) on attempt 1; 31/31 pass; 5 mutations each caught after tightening the absolute-path test · next: guide text
- 2026-12-04T19:45Z · implement · docs · findings 5-8 fixed; simulated new-project step 2 in a scratch copy: check-docs flags exactly the 3 lines step 3 names; found and fixed a zsh no-match error in the step 2 delete command · next: verify
- 2026-12-04T19:55Z · implement · verify · `make verify` → all gates passed; finding 9 (rule 11 trace) left for a human decision · next: commit, push, update PR body
- 2026-12-04T20:30Z · implement · trace · issue #54 created (labels `ai-first`, `size:M`; no `ready`); PR 52 body starts with `Closes #54`; PLAN-DOCS-01/02 `issue:` set · next: human adds `ready` to #54
