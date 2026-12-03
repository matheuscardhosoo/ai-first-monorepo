---
plan_id: "PLAN-AIF-19-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/19"
epic_id: "AIF-19"
spec_id: "AIF-19"
status: "completed"
agent_id: "claude-sonnet-5-5"
created_at: "2026-12-03T23:50:00Z"
locked_files:
  - path: ".ai/scripts/check-boundaries.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:50:00Z"
  - path: "packages/common/tests/test_check_boundaries.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:50:00Z"
---

# Execution plan: make check-boundaries ignore path strings in packages/common

Branch: `claude/aif-19-boundaries-imports-171c28` (from `origin/master` at 42d76b7).

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] `BoundaryValidator.main(["--root", tmp])` verified in `agentic_validator.py`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/check-boundaries.py` | exclusive | Replace the bare-string regex |
| `packages/common/tests/test_check_boundaries.py` | exclusive | New tests |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| (a) Python `from apps` flagged | test_check_boundaries.py :: test_python_from_apps | no |
| (b) Python `import packages` flagged | :: test_python_import_packages | no |
| (c) JS import flagged | :: test_js_import_from_apps | no |
| (d) path string passes | :: test_path_string_is_not_a_dependency | yes: failed with the old script |
| (e) comment passes | :: test_comment_is_not_a_dependency | no |
| JS path string and comment pass | :: test_js_path_string_and_comment_are_not_dependencies | yes: failed with the old script |
| Other JS/TS import forms stay flagged | :: test_other_js_import_forms | no |
| Repo gate passes | `make check-boundaries`, `make verify` | N/A |

Go and Rust files keep the old quoted-path check. The issue names only Python and JS/TS.

## 4. Steps
- [x] **Step 1:** Add the tests — verify: `python3 -m unittest discover -s packages/common/tests -v`
- [x] **Step 2:** Use import-aware patterns — verify: same command

## 5. Rollback
```bash
git checkout -- .ai/scripts/check-boundaries.py   # and delete the new test file
# then set status: failed (or rolled_back) to release the locks
```

## Run journal
- 2026-12-03T23:50Z · implement-issue · plan · locks taken · next: step 1
- 2026-12-03T23:59Z · implement-issue · steps 1-2, acceptance, self-review · no fix attempts needed; `make verify` exit 0 · next: PR, human review
