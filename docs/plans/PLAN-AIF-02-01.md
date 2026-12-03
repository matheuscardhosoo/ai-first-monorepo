---
plan_id: "PLAN-AIF-02-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/2"
epic_id: "AIF-02"
spec_id: "AIF-02"
status: "in_progress" # pending | in_progress | completed | failed | rolled_back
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
  - path: "packages/common/tests/__init__.py"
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
| `packages/common/tests/__init__.py`, `test_check_locks.py` | exclusive | Step 4: tests |
| `.github/workflows/*.yml` (2 files) | exclusive | Steps 5–6 |
| 6 skill files | exclusive | Step 7 |
| this plan | exclusive | Run journal |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Two in_progress plans lock same path → exit 1 | `packages/common/tests/test_check_locks.py :: test_collision_exits_1` | yes |
| completed plan ignored | `... :: test_completed_plan_ignored` | yes |
| dict and string list items | `... :: test_dict_and_string_items_collide` | yes |
| malformed frontmatter → exit 1 | `... :: test_malformed_frontmatter_is_violation` | yes |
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
- [ ] **Step 3:** Stdlib lock parser, unparseable plan = violation — verify: `make check-locks`
- [ ] **Step 4:** Add `packages/common/tests/test_check_locks.py` — verify: `python3 -m unittest discover -s packages/common/tests -v`
- [ ] **Step 5:** CI runs `make verify` only; workflow named `Build & Test` — verify: `grep -n "run:" .github/workflows/agent-pr-reviewer.yml`
- [ ] **Step 6:** Healer `workflow_dispatch` only + disabled comment
- [ ] **Step 7:** Skills: Gates section and `make verify` references — verify: `grep -c "make verify" ...`

## 5. Rollback
```bash
git stash            # or: git checkout -- <locked paths>
make clean
# then set status: failed (or rolled_back) to release the locks
```

## Run journal
- 2026-12-03T21:35Z · implement-issue · plan · Plan and locks written. Found: locally installed ruff reports 16 errors per Python domain and mypy 3 in agent-evals; CI has neither tool. · next: human decides how lint/type-check treat unconfigured tools.
