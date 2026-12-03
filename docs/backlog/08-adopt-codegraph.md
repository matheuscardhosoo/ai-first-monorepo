## Goal
Agents answer *code* questions ("how does X reach Y", "what breaks if I change Z", "which tests cover this diff") from a pre-built symbol/call graph instead of grep + Read loops, while `context-router` keeps answering *rule* questions. Wired as an optional, documented layer that degrades gracefully when not installed.

## Why (evidence)
- `context-router` indexes only `AGENTS.md` sections (`indexer.py` → `RepositoryContextScanner.scan` collects `AGENTS.md` files). Once a domain has real code, agents fall back to crawling — exactly what ADR 0002 set out to prevent.
- [CodeGraph](https://github.com/colbymchenry/codegraph) (MIT license) is a local tree-sitter + SQLite graph of symbols, edges and files for 30+ languages (TypeScript, Python, Go, Rust… — this repo's polyglot targets), served over MCP as one tool, `codegraph_explore`, plus a CLI (`explore`, `impact`, `callers`, `affected`, `cycles`, `status`). It auto-syncs on file change.
- Their published with-vs-without A/B across 7 repos (median of 4 runs): **35% lower cost, 57% fewer tokens, 46% less time, 71% fewer tool calls** (codegraph `AGENTS.md` → "Retrieval performance"). Treat these as their numbers, not ours — AIF-09 measures it here.
- Building our own code graph would duplicate thousands of tests' worth of language edge cases; adopting it is the cheap path. Our differentiator stays the SDLC/governance layer.
- Two features map directly onto existing goals: `codegraph affected --stdin` (only run tests the diff can reach → cheaper agent verification loops) and `codegraph cycles` (exits 1 on circular imports → strengthens the "No Circular Dependencies" invariant beyond `check-boundaries.py`'s package-level DAG).

## Context to load
- `.ai/mcp/servers.json` and `.ai/scripts/sync-mcp-configs.py` (from AIF-06)
- `Makefile` (target list), `.gitignore`, `AGENTS.md`
- `docs/adr/0002-hybrid-context-discovery-routing.md` (for ADR format)
- CodeGraph README sections "Get Started", "CLI Reference", "`codegraph affected`", "Telemetry": https://github.com/colbymchenry/codegraph#readme

## Scope
1. **ADR.** Create `docs/adr/0003-adopt-codegraph-for-code-intelligence.md` (same structure as ADR 0002): context (docs-only index), options (build own / adopt CodeGraph / grep-only), decision (adopt as optional layer), consequences (Node-free bundle install, `.codegraph/` per clone, anonymous telemetry disabled via `--no-telemetry`, index built by the human — never by an agent).
2. **Config.** Add to `.ai/mcp/servers.json`:
   ~~~json
   "codegraph": { "command": "codegraph", "args": ["serve", "--mcp", "--no-telemetry"], "default": false,
                  "description": "Code symbol/call graph (CodeGraph). Enable after `make code-index`." }
   ~~~
   `default: false` until AIF-09 shows a measured win on this repo; enable per machine with `AI_MCP_EXTRA=codegraph make install-agents`. Add `.codegraph/` to `.gitignore`.
3. **Do NOT run `codegraph install` in this repo** — it writes its own block into `CLAUDE.md`/`AGENTS.md`, which conflicts with AIF-03's wrappers. Our generator (AIF-06) is the only writer of MCP configs.
4. **Makefile targets** (each prints `SKIP: codegraph not installed — see docs/code-intelligence.md` and exits 0 when `command -v codegraph` fails):
   - `code-index` — `codegraph init` if `.codegraph/` is missing, else `codegraph sync`. `## (human-run) Build/refresh the code graph`.
   - `affected` — `git diff --name-only $${BASE:-origin/master}...HEAD | codegraph affected --stdin --quiet`.
   - `test-affected` — runs `python3 -m pytest -q` on the affected Python test files (skip with a message when the list is empty).
   - `cycles` — `codegraph cycles`; add `cycles` to `verify` (it skips cleanly when not installed).
5. **Docs.** Create `docs/code-intelligence.md` (≤ 60 lines): install (`curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh | sh` or `npm i -g @colbymchenry/codegraph`), `make code-index`, enabling the MCP server, the CLI commands we use, telemetry off (`codegraph telemetry off`), and the division of labour below.
6. **AGENTS.md** — add a 4-line "Navigation" block (this is what subagents see; codegraph found subagents only use the tool when the instructions *file* names it):
   ~~~markdown
   ## Navigation
   - Rules/conventions for a domain → `search_context` (MCP) or `make search-context INTENT="..."`.
   - Code (where/how/flow/impact) → if `.codegraph/` exists: `codegraph_explore` (MCP) or `codegraph explore "<symbols or question>"`; trust its output, don't re-grep it.
   - Which tests to run for your diff → `make test-affected`.
   ~~~
   Keep AGENTS.md within the AIF-04 budget.

## Out of scope
- Enabling codegraph by default (decided after AIF-09). Replacing `check-boundaries.py`.

## Acceptance criteria
- [ ] Without codegraph on PATH: `make code-index affected cycles; echo $?` prints three `SKIP` lines and `0`; `make verify` → 0.
- [ ] With codegraph installed (human or CI step): `make code-index && codegraph status | head -n 20` shows files indexed; `codegraph explore "search sync_index" | head -n 40` shows line-numbered source from `engine.py`.
- [ ] Touch `packages/context-router/context_router/engine.py` on a branch → `make affected` lists at least one file under `packages/context-router/tests/`. If it lists none, report it in the PR (tests that import via `sys.path` hacks may not resolve) and open a follow-up — do not hand-code a workaround.
- [ ] `AI_MCP_EXTRA=codegraph make install-agents && grep -c '"codegraph"' .mcp.json` → 1; plain `make install-agents` removes it again.
- [ ] `git check-ignore .codegraph` → `.codegraph`.
- [ ] ADR 0003 exists and `make check-context-budget` still passes.

## Suggested model tier
mid (Sonnet-class). ~45 minutes (+ a human to run `make code-index` once).

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-08-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-08-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-08: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
