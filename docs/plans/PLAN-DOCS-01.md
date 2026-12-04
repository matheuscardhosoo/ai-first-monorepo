---
plan_id: "PLAN-DOCS-01"
issue: "" # requested by the maintainer in a chat session on 2026-12-04 (no GitHub issue)
epic_id: ""
spec_id: ""
status: "completed"
agent_id: "claude-opus-5-5"
created_at: "2026-12-04T15:00:00Z"
locked_files:
  - path: "packages/common/tests/test_check_docs.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T15:00:00Z"
---

# Execution plan: Human guide (README + GitHub Pages) with a docs drift gate

## 1. Pre-flight
- [x] Work requested by the maintainer (Product Owner and architect) in chat on 2026-12-04.
- [x] `make check-locks` passes.
- [x] Signatures verified: `BaseAgenticValidator.add_violation()`, `BaseAgenticValidator.main(argv)`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/common/tests/test_check_docs.py` | exclusive | Tests for the new `check-docs` gate |

Files outside `apps/` and `packages/` (no lock needed): `README.md`, `docs/index.md`, `docs/_config.yml`, `docs/guide/*.md`, `.ai/scripts/check-docs.py`, `Makefile`, `.ai/skills/CONVENTIONS.md`.

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| A clean guide passes | `test_check_docs.py :: test_clean_guide_passes` | yes |
| An unknown `make` target in a guide fails | `test_check_docs.py :: test_unknown_make_target` | yes |
| Prose "make sure" is not a target | `test_check_docs.py :: test_prose_make_is_ignored` | yes |
| A broken relative link fails | `test_check_docs.py :: test_broken_relative_link` | yes |
| A broken GitHub blob link to this repo fails | `test_check_docs.py :: test_broken_repo_link` | yes |
| An undocumented make target, skill or agent fails | `test_check_docs.py :: test_reference_must_cover_*` | yes |

## 4. Steps
- [x] **Step 1:** Write failing tests — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 2:** Write `.ai/scripts/check-docs.py` and the `check-docs` target — verify: `make check-docs`
- [x] **Step 3:** Write README and the Pages guide — verify: `make check-docs`
- [x] **Step 4:** Wire the rule into CONVENTIONS (AGENTS.md left unchanged, see journal) — verify: `make verify`

## 5. Rollback
```bash
git checkout -- packages/common/tests/test_check_docs.py
# then set status: failed (or rolled_back) to release the locks
```

## Run journal
- 2026-12-04T15:00Z · implement · plan · plan written, lock on the test file · next: failing tests
- 2026-12-04T16:10Z · implement · tests · 16 tests written, failed (no script), then pass; 4 mutations each caught · next: guide pages
- 2026-12-04T16:40Z · implement · docs · README, docs/index.md and 6 guide pages written; `make check-docs` PASS · next: process wiring
- 2026-12-04T17:00Z · implement · verify · AGENTS.md pointer line first regressed INTENT-017 (rank 1→2); shortened it (attempt 1 of 2) · next: re-run eval-gate with plan completed
- 2026-12-04T18:00Z · implement · verify · shortened line still regressed INTENT-026 (rank 2→3, root 0.4152 vs 0.4222); removed the AGENTS.md line (attempt 2 of 2); upkeep rule stays in CONVENTIONS.md; `make verify` PASS · next: human review, enable Pages
