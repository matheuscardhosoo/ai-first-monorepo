---
plan_id: "PLAN-AIF-02-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/2"
epic_id: "AIF-02"
spec_id: "AIF-02"
status: "completed" # pending | in_progress | completed | failed | rolled_back
agent_id: "claude-opus-5-5"
created_at: "2026-12-03T21:35:00Z"
locked_files:
  - path: ".ai/scripts/run-domains.sh"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: ".ai/scripts/check-locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: "packages/common/tests/test_check_locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: ".github/workflows/agent-pr-reviewer.yml"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: ".github/workflows/agent-ci-healer.yml"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: ".ai/skills/CONVENTIONS.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: ".ai/skills/GITHUB.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: ".ai/skills/implement-issue/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: ".ai/skills/pr-lifecycle/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: ".ai/skills/architecture-standards/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: ".ai/skills/write-issue/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
  - path: "packages/context-router/pyproject.toml"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "packages/context-router/context_router/cli.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "packages/context-router/context_router/engine.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "packages/context-router/context_router/mcp_server.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "packages/context-router/context_router/watcher.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "packages/context-router/tests/test_resilience.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "packages/agent-evals/pyproject.toml"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "packages/agent-evals/agent_evals/gatekeeper.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "packages/agent-evals/agent_evals/raw_traversal.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "packages/agent-evals/agent_evals/router_traversal.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "packages/agent-evals/agent_evals/runner.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "packages/agent-evals/tests/test_evals.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:10:00Z"
  - path: "docs/plans/PLAN-AIF-02-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T21:35:00Z"
---

# Execution plan: AIF-02 Make quality gates actually fail

## 1. Pre-flight
- [x] Issue has the `ready` label (human added it on 2026-12-03, checked with `gh issue view 2`).
- [x] `make check-locks` passes.
- [x] Dependencies and signatures I will use are verified in the code or manifest (`BaseAgenticValidator.run`, `create_parser` with `--root`).

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/run-domains.sh` | exclusive | Step 1: new per-domain runner |
| `Makefile` | exclusive | Step 2: wire gates |
| `.ai/scripts/check-locks.py` | exclusive | Step 3: stdlib parser |
| `packages/common/tests/test_check_locks.py` | exclusive | Step 4: tests |
| `.github/workflows/*.yml` (2 files) | exclusive | Steps 5–6 |
| 6 skill files | exclusive | Step 7 |
| `packages/context-router/**`, `packages/agent-evals/**` (12 files) | exclusive | Step 8: fix ruff/mypy errors and opt in (human request, 2026-12-03) |
| this plan | exclusive | Run journal |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Two in_progress plans lock same path → exit 1 | `packages/common/tests/test_check_locks.py :: test_collision_exits_1` | yes |
| completed plan ignored | `... :: test_completed_plan_ignored` | yes |
| dict and string list items | `... :: test_dict_and_string_items_collide` | yes |
| malformed frontmatter → exit 1 | `... :: test_malformed_frontmatter_is_violation`, `test_missing_frontmatter_is_violation` | yes |
| `make verify` exit 0 on clean checkout | `make verify; echo "exit=$?"` | — |
| Failing assertion → `make test` exit 1 naming domain | manual mutation in `test_engine.py` | yes |
| Two temp plans → `make check-locks` JSON + exit 1 | manual temp plans | yes |
| `|| true` only in `clean` | `grep -n "|| true" Makefile` | — |
| `make help` lists verify, check-boundaries | `make help` | — |
| CI only runs `make verify` | `grep -n "run:" .github/workflows/agent-pr-reviewer.yml` | — |
| `## Gates` section | `grep -n "^## Gates" .ai/skills/CONVENTIONS.md` | — |

## 4. Steps
- [x] **Step 1:** Create `.ai/scripts/run-domains.sh` — verify: `bash .ai/scripts/run-domains.sh test`
- [x] **Step 2:** Wire Makefile targets + `verify` — verify: `make help; make verify`
- [x] **Step 3:** Stdlib lock parser, unparseable plan = violation — verify: `make check-locks`
- [x] **Step 4:** Add `packages/common/tests/test_check_locks.py` — verify: `python3 -m unittest discover -s packages/common/tests -v`
- [x] **Step 5:** CI runs `make verify` only; workflow named `Build & Test` — verify: `grep -n "run:" .github/workflows/agent-pr-reviewer.yml`
- [x] **Step 6:** Healer `workflow_dispatch` only + disabled comment
- [x] **Step 7:** Skills: Gates section and `make verify` references — verify: `grep -c "make verify" ...`
- [x] **Step 8 (added by human):** Fix ruff and mypy errors in context-router and agent-evals; add `[tool.ruff]`/`[tool.mypy]` so the gates run there — verify: `make lint type-check test`

## 5. Rollback
```bash
git stash            # or: git checkout -- <locked paths>
make clean
# then set status: failed (or rolled_back) to release the locks
```

## Run journal
- 2026-12-03T21:35Z · implement-issue · plan · Plan and locks written. Found: locally installed ruff reports 16 errors per Python domain and mypy 3 in agent-evals; CI has neither tool. · next: human decides how lint/type-check treat unconfigured tools.
- 2026-12-03T22:10Z · implement-issue · step 8 · Human chose opt-in lint/type-check by config, and asked to fix the ruff/mypy errors in a separate commit. Locks extended. · next: fix errors, add tool config.
- 2026-12-03T22:20Z · implement-issue · step 8 · Fixed 32 ruff errors (autofix, renamed `l`, `noqa: E402` after sys.path setup) and 3 mypy errors (`mypy_path`). Added `[tool.ruff]`/`[tool.mypy]`. CI installs pinned ruff 0.12.0, mypy 1.17.1, pytest 8.4.2. · next: acceptance criteria.
- 2026-12-03T22:40Z · implement-issue · acceptance · `make verify` exit 0. Mutation in test_engine.py → `make test` FAIL names packages/context-router. Two temp plans → check-locks.py exit 1 with 1 violation. Note: through `make`, a failed recipe exits 2 (GNU make), not 1. Lock test data now avoids `apps/` strings (check-boundaries flags string literals). Locks released. · next: push, open PR, prove CI green and red.
- 2026-12-03T23:00Z · implement-issue · CI proof · Build & Test green (run 47210523129), red on a temporary failing assertion (run 47210805086), green after revert (run 47210956670). · next: human review and merge.
