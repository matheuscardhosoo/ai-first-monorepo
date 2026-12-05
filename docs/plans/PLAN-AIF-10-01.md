---
plan_id: "PLAN-AIF-10-01"
issue: "#10"
epic_id: ""
spec_id: ""
status: "completed"
agent_id: "claude-opus-5-5-fork-aif-10"
created_at: "2026-12-04T19:20:21Z"
last_checkpoint: "2026-12-04T19:31:29Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: "docs/plans/PLAN-AIF-10-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:20:21Z"
  - path: "packages/agent-evals/agent_tasks.json"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:20:21Z"
  - path: "packages/agent-evals/scripts/ab_run.sh"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:20:21Z"
  - path: "packages/agent-evals/agent_evals/stream_parse.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:20:21Z"
  - path: "packages/agent-evals/agent_evals/ab_report.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:20:21Z"
  - path: "packages/agent-evals/agent_evals/ab_eval.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:20:21Z"
  - path: "packages/agent-evals/tests/test_agent_ab.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:20:21Z"
  - path: "packages/agent-evals/tests/fixtures/"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:20:21Z"
  - path: "packages/agent-evals/README.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:20:21Z"
  - path: "docs/evals/README.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:20:21Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:20:21Z"
---

# Execution plan: Real-agent A/B harness (AIF-10)

## 1. Pre-flight
- [x] Issue #10 has the `ready` label.
- [x] `make check-locks` passes.
- [x] Verified in `claude --help`: `-p`, `--output-format stream-json`, `--verbose`, `--model`, `--strict-mcp-config`, `--mcp-config`, `--permission-mode`, `--max-budget-usd`. `timeout` exists on this host; the script falls back to `gtimeout`, then `perl -e alarm`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `packages/agent-evals/agent_tasks.json` | exclusive | Scope 1: 6 tasks |
| `packages/agent-evals/scripts/ab_run.sh` | exclusive | Scope 2: one run in a detached worktree |
| `packages/agent-evals/agent_evals/stream_parse.py` | exclusive | Scope 3: parse + grade |
| `packages/agent-evals/agent_evals/ab_report.py` | exclusive | Scope 4: markdown report |
| `packages/agent-evals/agent_evals/ab_eval.py` | exclusive | Scope 5 (not named in the issue): the orchestrator behind `make eval-agents` — spend estimate, `CONFIRM` gate, loop over arms × tasks × N with an injectable runner, MCP config per arm. Kept in Python so it is unit-testable without real runs. |
| `packages/agent-evals/tests/test_agent_ab.py`, `tests/fixtures/` | exclusive | Scope 6 |
| `packages/agent-evals/README.md` | exclusive | Scope 7 |
| `docs/evals/README.md` | exclusive | Lists the new `AB-<date>.md` report kind |
| `Makefile` | exclusive | Scope 5: `eval-agents` target |

Raw runs go to `packages/agent-evals/out/` (already ignored by `out/` in `.gitignore`).

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Tokens summed over unique assistant message ids | test_agent_ab.py :: StreamParseTest.test_tokens_sum_unique_message_ids | yes (sum per event) |
| Tool calls grouped (Read/Grep/Glob/Bash/Edit/MCP) | StreamParseTest.test_tool_groups, test_duplicate_tool_use_block_counted_once | yes (no tool-id dedupe) |
| Duration, cost, final answer from `result` | StreamParseTest.test_result_fields | |
| Missing `result` → incomplete, no crash | StreamParseTest.test_missing_result_is_incomplete | |
| must_mention hit rate, case-insensitive | GradeTest.test_question_hit_rate | |
| Edit grade = verify exit 0 and no forbidden edit | GradeTest.test_edit_grade | yes (forbidden edits ignored) |
| Contamination: `none` arm Bash reaching router/codegraph, or any mcp__ call | ContaminationTest.* | yes (none arm forbids nothing) |
| Report: min–median–max, contamination column, header, contaminated excluded from summary | ReportTest.*, SummaryExclusionTest | yes (summary uses all runs) |
| Spend estimate; no run without confirm | AbEvalTest.test_estimate_without_confirm_runs_nothing | yes (no confirm gate) |
| codegraph arm skipped when CLI absent | AbEvalTest.test_codegraph_arm_skipped | |
| MCP config per arm | AbEvalTest.test_mcp_config_per_arm | |
| `ab_run.sh` with a stub `claude`: flags, worktree removed, checkout clean, only agent edits in `.changes` | RunScriptTest.test_stub_run_leaves_checkout_clean | yes (run in checkout, no cleanup, no setup commit, no push deny) |
| codegraph arm: CLI missing / index build fails → exit 3 | RunScriptTest.test_codegraph_arm_skips_* | |
| Reading router source is not contamination | ContaminationTest.test_reading_router_or_codegraph_sources_is_not_contamination | yes (substring match) |
| Incomplete run listed with exit code | ReportTest.test_incomplete_run_is_listed | |
| `make eval-agents` without CONFIRM | command: `make eval-agents` | |

## 4. Steps
- [x] **Step 1:** tasks file + failing tests + fixture — verify: `python3 -m unittest discover -s packages/agent-evals/tests` (red)
- [x] **Step 2:** stream_parse.py — verify: parser tests green
- [x] **Step 3:** ab_report.py — verify: report tests green
- [x] **Step 4:** ab_eval.py + ab_run.sh + Makefile — verify: all tests green, `make eval-agents`
- [x] **Step 5:** README sections — verify: `make check-agent-docs`
- [x] **Step 6:** `make verify`; review-panel (mode: code) on the diff

## 5. Rollback
```bash
git checkout -- Makefile packages/agent-evals docs/evals/README.md
git clean -fd packages/agent-evals
# then set status: failed
```

## Checkpoint
- Last finished step: Step 6
- Next step: none (completed)
- Open failure and hypothesis:
- Open questions (posted on the issue):

## Review rounds
| Round | MRS | Verdict | Findings (id: status) |
|---|---|---|---|

## Review findings (2026-12-04)
review-panel, mode code, 1 round, roles run in sequence by the implementing fork (no sub-agents): Contrarian, Premortem, Simplifier, Security & safety, Test skeptic.

| id | severity | role | location | finding | suggestion | response |
|---|---|---|---|---|---|---|
| R1 | major | Contrarian | stream_parse.py contamination | Substring `context-router` flags every none-arm `cat packages/context-router/...`, which the code questions need. | Match invocations (`*-context` targets, `context_router/cli`, `context-router.py`, `codegraph <cmd>`), not paths. | accepted — regex invocations + test |
| R2 | major | Security | ab_run.sh | The worktree shares the repo's remotes; with user-level allow rules the agent could `git push`. | Deny `Bash(git push:*)`. | accepted — `--disallowed-tools` + test |
| R3 | major | Premortem | ab_run.sh | Router arm pays the index cold start inside its timed run; a setup that touches tracked files would grade as agent edits. | Build the index in every arm before the run; commit setup on the detached HEAD. | accepted — setup + commit + test |
| R4 | major | Test skeptic | ab_report.py | No test for incomplete (timeout) runs or the codegraph index-build failure path. | Add tests. | accepted — 2 tests |
| R5 | minor | Premortem | ab_report.py | A run that failed (no login) shows no hint where the error is. | Print the raw-runs path in the header; point incomplete runs at `.stderr`. | accepted |
| R6 | minor | Simplifier | ab_eval.py / stream_parse.py | Arm → server map defined twice. | One map in stream_parse. | accepted |
| R7 | minor | Simplifier | ab_eval.py `report` | Subcommand beyond scope. | Drop. | rejected — 20 lines; rebuilds a report from paid runs after a crash without re-spending |

## Run journal
- 2026-12-04T19:20:21Z · implement-issue · plan · plan written, locks listed · next: check-locks, lock-acquire
- 2026-12-04T19:31:29Z · implement-issue · steps 1–6 · tests red then green (39 harness tests, 8 + 4 mutation checks), review-panel R1–R6 fixed, `make eval-agents` prints the estimate and exits 0 · next: human runs `make eval-agents CONFIRM=1 N=2 ARMS="none router" TASKS="q-rules-1 q-code-1"`
