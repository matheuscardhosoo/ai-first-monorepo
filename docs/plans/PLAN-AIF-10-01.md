---
plan_id: "PLAN-AIF-10-01"
issue: "#10"
epic_id: ""
spec_id: ""
status: "in_progress"
agent_id: "claude-opus-5-5-fork-aif-10"
created_at: "2026-12-04T19:20:21Z"
last_checkpoint: ""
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
- [ ] `make check-locks` passes.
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
| Tokens summed over unique assistant message ids | test_agent_ab.py :: StreamParseTest.test_tokens_sum_unique_message_ids | |
| Tool calls grouped (Read/Grep/Glob/Bash/Edit/MCP) | StreamParseTest.test_tool_groups | |
| Duration, cost, final answer from `result` | StreamParseTest.test_result_fields | |
| Missing `result` → incomplete, no crash | StreamParseTest.test_missing_result_is_incomplete | |
| must_mention hit rate, case-insensitive | GradeTest.test_question_hit_rate | |
| Edit grade = verify exit 0 and no forbidden edit | GradeTest.test_edit_grade | |
| Contamination: `none` arm Bash reaching router/codegraph, or any mcp__ call | ContaminationTest.* | |
| Report: min–median–max, contamination column, header, contaminated excluded from summary | ReportTest.* | |
| Spend estimate; no run without confirm | AbEvalTest.test_estimate_without_confirm_runs_nothing | |
| codegraph arm skipped when CLI absent | AbEvalTest.test_codegraph_arm_skipped | |
| MCP config per arm | AbEvalTest.test_mcp_config_per_arm | |
| `ab_run.sh` with a stub `claude`: output written, worktree removed, checkout clean | RunScriptTest.test_stub_run_leaves_checkout_clean | |
| `make eval-agents` without CONFIRM | command: `make eval-agents` | |

## 4. Steps
- [ ] **Step 1:** tasks file + failing tests + fixture — verify: `python3 -m unittest discover -s packages/agent-evals/tests` (red)
- [ ] **Step 2:** stream_parse.py — verify: parser tests green
- [ ] **Step 3:** ab_report.py — verify: report tests green
- [ ] **Step 4:** ab_eval.py + ab_run.sh + Makefile — verify: all tests green, `make eval-agents`
- [ ] **Step 5:** README sections — verify: `make check-agent-docs`
- [ ] **Step 6:** `make verify`; review-panel (mode: code) on the diff

## 5. Rollback
```bash
git checkout -- Makefile packages/agent-evals docs/evals/README.md
git clean -fd packages/agent-evals
# then set status: failed
```

## Checkpoint
- Last finished step:
- Next step: Step 1
- Open failure and hypothesis:
- Open questions (posted on the issue):

## Review rounds
| Round | MRS | Verdict | Findings (id: status) |
|---|---|---|---|

## Run journal
- 2026-12-04T19:20:21Z · implement-issue · plan · plan written, locks listed · next: check-locks, lock-acquire
