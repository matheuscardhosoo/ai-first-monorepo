# Agent Evals (`packages/agent-evals`)

Standalone, decoupled evaluation and A/B benchmarking module for the AI-First Monorepo Context Router.

Based on industry methodologies from:
- [AI in the SDLC: Developer Productivity and Time Savings (Google Cloud)](https://cloud.google.com)
- [The AI-Native SDLC Playbook (Anthropic Claude)](https://claude.com/resources/articles/the-ai-native-sdlc-playbook)

---

## 1. Architectural Purpose & Decoupling

In an autonomous multi-agent monorepo, AI software engineers need to discover localized domain rules (`AGENTS.md`) without:
1. Crawling the raw filesystem (consuming thousands of tokens and multiple tool turns).
2. Losing track of global invariants (Root Governance).
3. Missing implicit cross-domain contracts (Dependencies).

`packages/agent-evals` exists to continuously measure, evaluate, and gate the context routing layer. It is **completely decoupled** from production applications (`apps/*`) and shared domain logic (`packages/*`), ensuring that benchmark infrastructure never pollutes production runtimes or deployment artifacts.

```
                    ┌───────────────────────────────┐
                    │  Developer / Agent Intent     │
                    └───────────────┬───────────────┘
                                    │
               ┌────────────────────┴────────────────────┐
               ▼                                         ▼
   [Path A: Simulated Traversal]                 [Path B: Hybrid Router]
   - Recursive directory scan                - Sub-5ms SQLite FTS5 + Dense Vector
   - Regex grep over all files               - Always-on Root Governance
   - Large context window                     - Auto-appended Dependencies
   - Simulated, not a real agent             - Lean synthesized prompt
               │                                         │
               └────────────────────┬────────────────────┘
                                    │
                                    ▼
                      ┌───────────────────────────┐
                      │    packages/agent-evals   │
                      │  - Token Reduction Rate   │
                      │  - First-Pass Accuracy    │
                      │  - Latency / Speedup      │
                      │  - Top-3, MRR, no-match   │
                      │  - Git Pre-commit Gate    │
                      └───────────────────────────┘
```

---

## 2. Tracked Metrics & Methodologies

Every reported number is measured. The package computes no cost or time-saving figure from an assumption.

### 2.1 Retrieval accuracy
- **Top-1:** the primary domain equals the expected domain or an acceptable domain.
- **Top-3:** an acceptable domain appears in the top 3 results.
- **MRR:** mean of 1/rank of the first acceptable domain (0 when absent).
- **No-match accuracy:** a negative intent (`expected_domain = None`) is correct when the engine's `best_score` is below `NO_MATCH_SCORE` (0.45, just under the lowest `best_score` of the 8 original intents). The report also prints the share of positive intents below this cutoff, because harder positive questions can score under it too.
- **Per-category accuracy:** Keyword, Paraphrase, Cross-domain, Governance, Negative.

### 2.2 Token reduction and tokens saved per query
$$\text{Token Reduction Rate} = \frac{\text{Tokens}_{\text{raw}} - \text{Tokens}_{\text{router}}}{\text{Tokens}_{\text{raw}}} \times 100\%$$

The baseline is a **simulated raw traversal** (`raw_traversal.py`). It is a script that mimics a naive agent, not a real agent run. `make eval-agents` covers real agent runs.

### 2.3 Retrieval latency
Wall-clock time of each retrieval call, in ms. The report prints the measured ratio, even when the router is slower.

### 2.4 Golden regression gate
`expected.json` stores, for each intent ID, the accepted top-1 domain and the rank of the expected domain. `make eval-gate` fails with a JSON violation (intent ID, expected vs got) when a rank gets worse. Rank `null` means "not in the top 3". A non-object file is a violation, not a crash. Update the file only when the new ranking is the wanted one and the PR says why: `make eval-accept`.

---

## 3. CLI Commands & Usage

All commands can be invoked via the root `Makefile` or directly through Python:

### 3.1 Run Full A/B Benchmark
Executes all benchmark intents and prints a GitHub-flavored markdown report:
```bash
make eval
# Or directly:
PYTHONPATH="packages/agent-evals:packages/context-router" python3 packages/agent-evals/agent_evals/runner.py
```

To export results as JSON:
```bash
PYTHONPATH="packages/agent-evals:packages/context-router" python3 packages/agent-evals/agent_evals/runner.py --json
```

To persist the report to `docs/evals/`:
```bash
PYTHONPATH="packages/agent-evals:packages/context-router" python3 packages/agent-evals/agent_evals/runner.py --output docs/evals/latest.md
```

### 3.2 Run Quality Gatekeeper
Enforces the top-3 + no-match accuracy threshold (default 85%; top-3 hits plus correct no-matches, not the top-1 "overall accuracy" of `make eval`) and the golden file `expected.json`. `make verify`, and so CI, runs it:
```bash
make eval-gate
make eval-accept   # print rank changes, rewrite expected.json; refuses below the threshold (gatekeeper.py --accept --force overrides)
# Or strict 100% threshold:
PYTHONPATH="packages/agent-evals:packages/context-router" python3 packages/agent-evals/agent_evals/gatekeeper.py --strict
```

### 3.3 Run Unit Tests
```bash
PYTHONPATH="packages/agent-evals:packages/context-router" python3 -m unittest discover -s packages/agent-evals/tests
```

---

## 4. Pre-commit & CI Integration

Following the *Claude AI-Native SDLC Playbook*, any developer or autonomous agent modifying or relocating an `AGENTS.md` file must prove that context discovery remains intact before committing code.

The gatekeeper runs automatically in:
1. **Git Pre-commit Hook (`.githooks/pre-commit`):**
   - Automatically re-indexes staged `AGENTS.md` files and stages `INDEX.json` and `MAP.md`.
   - Executes `agent_evals.gatekeeper` only when `AGENTS.md`, `packages/context-router/` or `packages/agent-evals/` is staged.
   - Rejects the commit if accuracy drops below the threshold or any intent's rank gets worse.
2. **CI Pull Request Workflows:**
   - Ensures PRs cannot merge if domain boundary relocations break agent discovery.

---

## 5. Agent Self-Tuning Guide (Continuous Optimization)

Autonomous agents can utilize the generated evaluation metrics to self-tune the scoring weights of `packages/context-router`.

### Composite Retrieval Scoring Formula:
$$\text{Score} = w_{\text{semantic}} S_{\text{semantic}} + w_{\text{lexical}} S_{\text{lexical}} + w_{\text{domain}} S_{\text{domain}} + w_{\text{title}} S_{\text{title}}$$

Default configuration:
- $w_{\text{semantic}} = 0.40$
- $w_{\text{lexical}} = 0.35$
- $w_{\text{domain}} = 0.15$
- $w_{\text{title}} = 0.10$

### Self-Tuning Heuristics:
1. **High Semantic Drift (Exact identifier misses):**
   - *Symptom:* The agent searches for a specific symbol (e.g. `authMiddleware`) but retrieves a generic overview chunk.
   - *Action:* Increase lexical weight ($w_{\text{lexical}} \to 0.45$) and decrease semantic weight ($w_{\text{semantic}} \to 0.30$).
2. **Vocabulary Mismatch (Synonym misses):**
   - *Symptom:* The developer asks "Where is credential verification?" and misses `packages/auth` because the word "credential" appears infrequently.
   - *Action:* Increase semantic subword weight ($w_{\text{semantic}} \to 0.50$) and domain boost ($w_{\text{domain}} \to 0.20$).
3. **Cross-Domain Ambiguity:**
   - *Symptom:* Gateway and database share similar routing tokens.
   - *Action:* Increase section title boost ($w_{\text{title}} \to 0.20$) and domain boost ($w_{\text{domain}} \to 0.25$).

Evaluation results saved in `docs/evals/` allow continuous agents (Skill 07 Evaluator) to run hyperparameter sweeps and store optimal weights in `packages/context-router/context_router/engine.py`.

---

## 6. Real-agent A/B (`make eval-agents`) — costs money

The retrieval benchmark above simulates an agent. This harness runs a **real** headless Claude Code agent on the same tasks in up to three arms and measures what it does:

| Arm | MCP servers given to the agent |
|---|---|
| `none` | none (`{"mcpServers":{}}`) |
| `router` | context-router |
| `router+codegraph` | context-router + codegraph (skipped with a message when `codegraph` is not installed or `.codegraph/` cannot be built) |

### How to run
```bash
make eval-agents                                   # prints the run plan and max spend; runs nothing
make eval-agents CONFIRM=1 N=2 ARMS="none router" TASKS="q-rules-1 q-code-1"
```
Variables: `N` (runs per arm and task, default 2), `ARMS`, `TASKS` (ids from `agent_tasks.json`; empty = all 6), `MODEL` (default `sonnet`), `BUDGET` (USD cap per run, default 1). The max spend is `runs × BUDGET`. Nothing runs without `CONFIRM=1`. CI never runs it.

Each run (`scripts/ab_run.sh <arm> <task> <n>`) checks out `HEAD` in a detached `git worktree` in a temp dir, builds the context-router index there in every arm (so the router arm pays no cold start) and commits that setup on the detached HEAD (so only the agent's edits are graded), runs `claude -p … --output-format stream-json --verbose --strict-mcp-config --mcp-config <arm config> --permission-mode acceptEdits --max-budget-usd $BUDGET` with a 10-minute timeout and `git push` denied (the worktree shares your remotes), and removes the worktree. Your user-level settings and `CLAUDE.md` load in every arm alike. The agent sees committed `HEAD`, not your uncommitted changes. Your checkout is not touched: the report `docs/evals/AB-<date>.md` is the only new file. Raw streams stay in `packages/agent-evals/out/<timestamp>/` (git-ignored); `ab_eval.py report --out <dir>` rebuilds a report from them.

### Tasks (`agent_tasks.json`)
3 rule questions, 2 code questions about `packages/context-router`, and 1 small edit (`--json` for `.ai/scripts/context-budget.py`). Each task has `must_mention` strings (questions), a `verify_cmd` (edits) and `forbidden_edits` globs.

### Metrics (`agent_evals/stream_parse.py`)
- **Turns:** unique assistant message ids.
- **Tool calls:** unique `tool_use` blocks, grouped as Read, Grep/Glob, Bash, Edit (Edit/Write/MultiEdit), MCP, Other.
- **Tokens:** input + output + cache read + cache creation, summed **once per unique assistant message id**. The final `result.usage` is not used: it covers only the last turn.
- **Duration and cost:** `duration_ms` and `total_cost_usd` of the final `result` event. A run without it (timeout, crash) is listed as incomplete.
- **Grade:** share of `must_mention` strings in the final answer (case-insensitive) for questions; 1 if `verify_cmd` exits 0 for edits. 0 if the agent changed a path matching `forbidden_edits`.
- **Contamination:** a run that reaches a layer its arm does not have — in the `none` arm a `Bash` command that calls the router (`make search-context` and the other `*-context` targets, `context_router/cli.py`, `.ai/scripts/context-router.py`) or the `codegraph` CLI; in the `router` arm a `codegraph` call; in any arm an MCP call to a server outside the arm. Reading the router's source (`cat packages/context-router/...`) is not contamination: the code questions need it. Contaminated runs are listed in the report and left out of the summary.

### Reading the report
Every cell is **min–median–max** over the runs. Run-to-run variance is large: **never conclude from one run**, and treat overlapping ranges as no difference. Optimize for wall-clock, tool calls and Reads; cost follows.

The model is pinned to the **mid tier (Sonnet) for every arm on purpose**: a stronger model's tool use hides the gaps a cheaper agent hits, and this repo must work for cheaper agents. Do not change defaults (for example codegraph `default: true`) from these numbers in the same PR: open a follow-up issue with the report.
