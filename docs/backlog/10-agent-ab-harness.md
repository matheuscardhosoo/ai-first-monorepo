## Goal
One command runs the same tasks with a real coding agent in different arms — **no MCP**, **context-router**, **context-router + codegraph** — and produces a markdown report of tool calls, Reads/Greps, turns, duration, tokens and cost, with ranges over ≥ 2 runs per arm. This is the evidence for every "saves tokens" claim in this repo, and the test for enabling codegraph by default (AIF-08).

## Why (evidence)
- Current numbers come from a retrieval simulation (AIF-09). Whether an agent actually *uses* `search_context`, and whether that lowers cost, has never been measured.
- Codegraph's methodology (`docs/AGENTS.md` → "Validation methodology"; `scripts/agent-eval/run-agent.sh`) — the parts worth copying:
  - Headless runs: `claude -p "<task>" --output-format stream-json --verbose --strict-mcp-config --mcp-config '<json>'` give an exact per-tool sequence and cost.
  - **≥ 2 runs per arm; report the range, never a single run** ("run-to-run variance is large — never conclude from n=1").
  - **Floor model:** every arm runs the same mid-tier model (Sonnet). "A stronger model's tool-use covers up the salience/sufficiency problems a weaker one exposes" — and this repo's goal is to work for cheaper agents.
  - **Sum usage per assistant turn**, not the final `result.usage` (which reports only the last turn in current Claude Code) — they had published a token figure that turned out wrong because of this.
  - **Contamination check:** the no-MCP arm must not reach the tool another way (they found 14/15 baseline runs calling their CLI through Bash). Here: no `Bash` call containing `search-context`, `context-router` or `codegraph`.
  - Optimize for **wall-clock + tool-call count + Reads**, cost falls out of that.

## Context to load
- `.ai/mcp/servers.json` and `.ai/scripts/sync-mcp-configs.py` (AIF-06)
- `packages/agent-evals/README.md` (for style), `Makefile` (target list)
- Claude Code headless docs: https://docs.claude.com/en/docs/claude-code/headless

## Scope
1. **Tasks file** `packages/agent-evals/agent_tasks.json` — 6 tasks, each `{id, prompt, kind: "question"|"edit", must_mention: [strings], forbidden_edits: [globs]}`:
   - 3 rule questions (e.g. "What must I do before modifying a file in packages/? Answer in 5 bullets."), `must_mention` = the key rule tokens (`check-locks`, `in_progress`, …).
   - 2 code questions about `packages/context-router` (e.g. "How does search keep the index fresh? Name the functions involved.") — `must_mention`: `sync_index`, …
   - 1 small edit task on a throwaway copy (e.g. "Add a `--json` flag to `.ai/scripts/context-budget.py`") with `kind: "edit"`; graded by running a command listed in the task (`verify_cmd`).
2. **Runner** `packages/agent-evals/scripts/ab_run.sh <arm> <task_id> <run_n>`:
   - Copies the repo to a temp dir with `git worktree add --detach` (so edits never touch your checkout); removes it afterwards.
   - Builds the MCP config per arm: `none` → `{"mcpServers":{}}`; `router` → context-router only; `router+codegraph` → plus codegraph (skip the arm with a message if `codegraph` isn't installed or `.codegraph/` can't be built).
   - Runs `claude -p "$PROMPT" --output-format stream-json --verbose --model "${MODEL:-sonnet}" --strict-mcp-config --mcp-config "$CFG" --permission-mode acceptEdits --max-budget-usd "${BUDGET:-1}"` with a 10-minute timeout; writes `out/<arm>/<task>/<n>.jsonl`.
3. **Parser** `packages/agent-evals/agent_evals/stream_parse.py` (stdlib): from the JSONL compute — turns; tool calls by name (group `Read`, `Grep`, `Glob`, `Bash`, `Edit`/`Write`, `mcp__*`); tokens = sum of `message.usage` (input, output, cache read, cache creation) over **unique** assistant `message.id`s; duration and `total_cost_usd` from the final `result` event; final answer text. Grade: `must_mention` hit-rate (case-insensitive) for questions, `verify_cmd` exit code for edits. Contamination flag for the `none` arm as described above.
4. **Report** `packages/agent-evals/agent_evals/ab_report.py` → `docs/evals/AB-<date>.md`: per task × arm table with min–median–max for each metric, grade, and contamination flags; a summary table across tasks; a header with date, git SHA, model, n per arm, and the exact command. Contaminated runs are listed and excluded from the summary.
5. **Makefile** `eval-agents` (`## (costs money) Real-agent A/B; N=2 runs per arm`) with vars `N`, `ARMS`, `TASKS`, `MODEL`. Print the estimated max spend (`runs × BUDGET`) and require `CONFIRM=1` to start.
6. **Unit tests** for the parser using a small hand-written JSONL fixture (2 assistant messages sharing an id, 1 tool_use each, one MCP call, a result event) — no network.
7. **README** section in `packages/agent-evals/README.md`: how to run, what each metric means, "never conclude from one run", and that the model is pinned to the mid tier on purpose.

## Out of scope
- CI execution (costs money; human-run). Interactive/TUI harness. Changing defaults based on results — open a follow-up issue with the numbers instead.

## Acceptance criteria
- [ ] `python3 -m unittest discover -s packages/agent-evals/tests 2>&1 | tail -n 5` → OK (parser tests pass offline).
- [ ] `make eval-agents` without `CONFIRM=1` prints the spend estimate and exits 0 without running anything.
- [ ] Human-run: `make eval-agents CONFIRM=1 N=2 ARMS="none router" TASKS="q-rules-1 q-code-1"` produces `docs/evals/AB-<date>.md` with 8 runs, min–median–max columns, and a contamination column.
- [ ] Your checkout is unchanged after a run (`git status --short` empty apart from the new report).
- [ ] `make verify` → 0.

## Suggested model tier
mid (Sonnet-class) to build; frontier review of the report format is worthwhile. ~2 hours.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-10-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-10-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-10: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
