# Code intelligence (CodeGraph)

CodeGraph is an optional, local symbol and call graph for this repo. Why we adopt it and its limits: [ADR 0004](adr/0004-adopt-codegraph-for-code-intelligence.md). Every `make` target below prints `SKIP: codegraph not installed` and exits 0 until you install it.

## Division of labour
| Question | Tool |
|---|---|
| Rules and conventions of a domain | `search_context` (MCP) or `make search-context INTENT="..."` |
| Where is X, how does X reach Y, what breaks if I change Z | `codegraph_explore` (MCP) or `codegraph explore "<symbols or question>"` |
| Which tests cover my diff | `make test-affected` |

## Install (human, once per machine)
Pick one:
```bash
curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh | sh
npm i -g @colbymchenry/codegraph
```
Then turn telemetry off: `codegraph telemetry off`.

Do **not** run `codegraph install` in this repo. It writes its own block into `CLAUDE.md` and `AGENTS.md`, and `make check-agent-docs` fails.

## Build the index (human, once per clone or worktree)
```bash
make code-index   # codegraph init the first time, codegraph sync after
```
`.codegraph` is git-ignored. Agents never build it; `make agent-start` refreshes it only when it already exists.

## Enable the MCP server
The `codegraph` entry in `.ai/mcp/servers.json` has `default: false`, so committed configs never include it. Enable it for yourself:
```bash
AI_MCP_EXTRA=codegraph make install-agents
```
This prints a `claude mcp add --scope local ...` command and JSON for Cursor, Gemini and Codex. Run or paste them; committed files stay unchanged.

## CLI commands we use
| Command | What it does |
|---|---|
| `make affected [BASE=origin/master]` | Lists the files the branch diff can reach (`codegraph affected --stdin --quiet`). |
| `make test-affected [BASE=origin/master]` | Runs `pytest` on the affected `test_*.py` / `*_test.py` files only. |
| `make cycles` | Fails on circular imports. Part of `make verify`. Skips until `make code-index` has built `.codegraph/`. |
| `codegraph status` | Shows what is indexed. |
| `codegraph explore "<question>"` | Returns line-numbered source for the symbols involved. Trust it; do not re-grep. |
| `codegraph impact <symbol>` / `codegraph callers <symbol>` | Shows who depends on a symbol. |

Default: off. Turn it on by default only after a real-agent A/B run (`ARMS="none router router+codegraph"`) shows a measured win.
