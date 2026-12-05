# ADR 0004: Adopt CodeGraph as the Optional Code-Intelligence Layer

## Status
Accepted (optional layer, `default: false` until a measured win on this repo)

## Context
`packages/context-router` (ADR 0002) indexes only `AGENTS.md` sections. It answers *rule* questions ("what are the conventions of this domain?") but not *code* questions ("how does X reach Y?", "what breaks if I change Z?", "which tests cover this diff?"). Once a domain has real code, agents fall back to grep + Read loops, the crawling that ADR 0002 set out to prevent.

[CodeGraph](https://github.com/colbymchenry/codegraph) (MIT license) builds a local tree-sitter + SQLite graph of symbols, edges and files for 30+ languages, including this repo's TypeScript, Python, Go and Rust. It serves the graph over MCP as one tool (`codegraph_explore`) and a CLI (`explore`, `impact`, `callers`, `affected`, `cycles`, `status`). Its published with-vs-without A/B (7 repos, median of 4 runs) reports 35% lower cost, 57% fewer tokens and 71% fewer tool calls. Those are its numbers, not ours: AIF-09/AIF-10 measure it here.

## Options Considered

### Option A: Build our own code graph
- **Pros:** No external dependency; full control over the schema.
- **Cons:** Duplicates years of per-language parser edge cases and tests. Our differentiator is the SDLC and governance layer, not parsing.

### Option B: Adopt CodeGraph as an optional layer — **SELECTED**
- **Pros:** Mature, multi-language, local-only, one MCP tool. `codegraph affected --stdin` gives diff-scoped test selection; `codegraph cycles` exits 1 on circular imports, which strengthens hard rule 3 below the package level.
- **Cons:** An extra binary per machine and an index per clone. Anonymous telemetry is on by default.

### Option C: Grep-only (status quo)
- **Pros:** Zero setup.
- **Cons:** High token cost and multi-turn tool loops for every code question.

## Decision
We adopt **Option B** as an optional, opt-in layer:

1. **Division of labour:** `context-router` answers rule questions; CodeGraph answers code questions. Root `AGENTS.md` names both in its "Navigation" block.
2. **MCP config:** `.ai/mcp/servers.json` has a `codegraph` entry with `default: false` and `--no-telemetry`. A developer enables it per machine with `AI_MCP_EXTRA=codegraph make install-agents`. `.ai/scripts/sync-mcp-configs.py` stays the only writer of MCP configs.
3. **No `codegraph install` in this repo:** that command writes its own block into `CLAUDE.md`/`AGENTS.md`, which breaks the thin-wrapper rule (`make check-agent-docs`).
4. **Makefile targets:** `code-index` (human-run), `affected`, `test-affected` and `cycles`. Each prints a `SKIP` line and exits 0 when `codegraph` is not on PATH. `cycles` is part of `make verify`.
5. **Index ownership:** a human builds the index with `make code-index`. `.codegraph` is git-ignored; each clone or worktree has its own. Agents never install CodeGraph or build its index; `make agent-start` only refreshes an index that already exists.

## Consequences

### Positive
- Code questions get one graph query instead of many grep and Read calls.
- Agents can run only the tests the diff can reach (`make test-affected`).
- `make verify` gains a file-level cycle check where CodeGraph is installed.

### Negative & Mitigations
- **Extra install step:** the layer is invisible until a human installs CodeGraph. *Mitigation:* every target skips cleanly; `docs/code-intelligence.md` has the steps.
- **Telemetry:** *Mitigation:* the MCP entry passes `--no-telemetry`; the docs say to run `codegraph telemetry off` once.
- **Gate differs by machine:** `cycles` only checks where CodeGraph is installed. *Mitigation:* `check-boundaries.py` still enforces the package-level DAG everywhere.
- **Unmeasured here:** *Mitigation:* `default: false` until the AIF-10 A/B (`ARMS="none router router+codegraph"`) shows a win.

## Compliance & Enforcement
- `make check-mcp-configs` keeps committed MCP configs to the default set, so `codegraph` never lands in `.mcp.json` by accident.
- `make check-agent-docs` fails if a `codegraph install` block is written into a wrapper file.
