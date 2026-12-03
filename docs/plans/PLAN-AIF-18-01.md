---
plan_id: "PLAN-AIF-18-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/18"
epic_id: "AIF-18"
spec_id: "AIF-18"
status: "completed"
agent_id: "claude-sonnet-5-5"
created_at: "2026-12-03T22:00:00Z"
locked_files:
  - path: "packages/common/pyproject.toml"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:00:00Z"
  - path: "packages/common/agentic_validator.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:00:00Z"
  - path: "packages/common/tests/test_check_locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:00:00Z"
---

# Execution plan: add a manifest to packages/common

Branch: `claude/aif-18-common-manifest-ad4ee8` (worktree branch, set by the orchestrator).

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] `run-domains.sh` detection of `pyproject.toml`, `[tool.ruff]` and `[tool.mypy]` read in the code.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/common/pyproject.toml` | exclusive | New manifest |
| `packages/common/agentic_validator.py` | exclusive | Remove unused import |
| `packages/common/tests/test_check_locks.py` | exclusive | Temporary probe only; reverted, no net change |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| `make test` runs `packages/common` | command: `make test` (red before: `SKIP packages/common`) | yes, by probe |
| `make lint` passes the domain | command: `make lint` | red before step 2 |
| `make type-check` passes the domain | command: `make type-check` | N/A |
| A failing test fails the gate | `self.fail("probe")` in `test_check_locks.py` | yes |

## 4. Steps
- [x] **Step 1:** Create `packages/common/pyproject.toml` — verify: `make test 2>&1 | grep common`
- [x] **Step 2:** Remove unused `import sys` — verify: `make lint 2>&1 | grep common`
- [x] **Step 3:** Confirm type-check — verify: `make type-check 2>&1 | grep common`

## 5. Rollback
```bash
git checkout -- packages/common   # and delete packages/common/pyproject.toml
# then set status: failed (or rolled_back) to release the locks
```

## Run journal
- 2026-12-03T22:00Z · implement-issue · plan · locks taken · next: step 1
- 2026-12-03T22:40Z · implement-issue · steps 1-3, acceptance · all criteria pass; probe gave `exit=2` and was reverted; `make verify` exit 0; `make test` rewrites the `generated_at` field of `INDEX.json` (restored, not committed) · next: PR, human review
