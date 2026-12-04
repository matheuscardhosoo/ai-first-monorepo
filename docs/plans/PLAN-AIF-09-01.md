---
plan_id: "PLAN-AIF-09-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/9"
epic_id: "AIF-09"
spec_id: "AIF-09"
status: "completed"
agent_id: "claude-sonnet-5-5"
created_at: "2026-12-04T13:00:00Z"
locked_files:
  - path: "docs/plans/PLAN-AIF-09-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/agent-evals/agent_evals/datasets.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/agent-evals/agent_evals/metrics.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/agent-evals/agent_evals/benchmark.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/agent-evals/agent_evals/gatekeeper.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/agent-evals/agent_evals/router_traversal.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:50:00Z"
  - path: "packages/agent-evals/agent_evals/runner.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/agent-evals/agent_evals/__init__.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/agent-evals/tests/test_evals.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/agent-evals/expected.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/agent-evals/README.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/agent-evals/AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/context-router/context_router/engine.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "packages/context-router/tests/test_engine.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "docs/evals/EVAL-2026-11-06.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "docs/evals/EVAL-2026-12-04.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "AGENTS.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T15:30:00Z"
  - path: "INDEX.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
  - path: "MAP.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T13:00:00Z"
---

# Execution plan: AIF-09 honest retrieval evals

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] Signatures verified in code (`search_context`, `BaseAgenticValidator`).

## 2. Scope reconciliation (repo evolved since the issue)
- Stacked on `aif-11` (PR #30). Pre-commit hook runs `make eval-gate` when `packages/agent-evals/` is staged, so the gate must stay green at every commit.
- Package `AGENTS.md` budget is 2,500 bytes: keep the edit size-neutral.
- Engine change (`best_score`) is in `packages/context-router`, as the issue asks. Locked above.
- `INDEX.json` and `MAP.md` are refreshed by the pre-commit hook when `AGENTS.md` changes.

## 3. Test list
| Acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| No removed KPIs | `test_evals.py::test_removed_fields_absent` + grep | no |
| Dataset >= 32, categories counts | `test_evals.py::test_benchmark_dataset_integrity` | no |
| best_score in engine result | `test_engine.py::test_best_score_present` | no |
| Negative intent scoring, MRR, top-3 | `test_evals.py::test_metrics_*` | no |
| Golden regression detection | `test_evals.py::test_golden_regression_detected` | no |
| Deterministic gate | `test_evals.py::test_gate_output_deterministic` | no |

## 4. Steps
- [x] **Step 1:** Engine `best_score` (test first) — verify: `make test-domain DOMAIN=packages/context-router`
- [x] **Step 2:** Dataset 32+ intents, metrics (top-3, MRR, per-category, no-match), drop KPIs — verify: `make test-domain DOMAIN=packages/agent-evals`
- [x] **Step 3:** Golden file, gate, `eval-accept`, determinism — verify: acceptance commands
- [x] **Step 4:** Docs, report, supersede note — verify: grep acceptance
- [x] **Step 5:** `make verify`

## 5. Rollback
```bash
git stash
make clean
# then set status: failed
```

## Run journal
- 2026-12-04T13:00Z · implement-issue · plan · plan created on aif-09 stacked on aif-11 · next: step 1
- 2026-12-04T13:40Z · implement-issue · steps 1-4 · engine best_score, 32 intents, new metrics, golden gate, eval-accept, docs · failures recorded (INTENT-009, 010, 012, 014 miss top 3); thresholds set: gate 85% (measured 87.5%), eval 70% (measured 71.9%) · next: make verify, PR
- 2026-12-04T13:45Z · implement-issue · golden · editing agent-evals AGENTS.md (stale metric text) moved INTENT-015 rank 2->3 and INTENT-013 3->2; expected.json re-accepted, disclosed in PR · next: make verify
- 2026-12-04T13:50Z · implement-issue · locks · added router_traversal.py (needs best_score passthrough) to locked_files after the fact · next: PR
- 2026-12-04T15:00Z · implement-issue · review fixes · rebased on master (PR 30 merged; intent IDs shifted +1 after ISSUE-33 INTENT-009); fixing 6 code-review findings within existing locks · next: failing tests
- 2026-12-04T15:45Z · implement-issue · review fixes · 6 failing tests then green; verify runs eval-gate (CI); gate metric renamed top3_or_no_match_accuracy; non-object expected.json is a violation; eval-accept prints rank changes and refuses below threshold without --force; report shows positives below NO_MATCH_SCORE (41.4%); INTENT-016 regression fixed at the source by stating the sign-off order in root AGENTS.md rule 6 (AGENTS.md added to locks); threshold 0.85 and existing golden ranks unchanged, only INTENT-009 added; 1 fix attempt (mypy) · next: PR
