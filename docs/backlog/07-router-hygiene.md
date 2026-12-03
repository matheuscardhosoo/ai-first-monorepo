## Goal
Every `search_context` answer carries only what the agent doesn't already have, the MCP surface shrinks to the tools agents actually need, expected "nothing found" situations return guidance instead of errors, and domains that have no code yet are labelled as such.

## Why (evidence)
- **Duplicate tokens on every call.** `ContextSearchEngine.search()` (`engine.py`) "unconditionally pins Root Governance" from `_get_root_governance()` into `synthesized_context`. Those invariants come from root `AGENTS.md`, which every agent already has in its instructions file. Each search pays for them again.
- **Six tools where two do the job.** `mcp_server.py` lists `search_context`, `get_active_session`, `get_topological_map`, `get_domain_context`, `sync_context`, `reindex_context`. `search()` already calls `sync_index()` itself, and the map is already exposed as an MCP *resource*. Codegraph measured this: it went from a menu of tools to **one** default tool because "one strong tool steers agents better than a menu of narrower ones — fewer mis-picks, and it saves context every session" (README → MCP Tools); extra tools stay available behind an env var (`CODEGRAPH_MCP_TOOLS`).
- **No server-level guidance.** The `initialize` result has no `instructions` field, so the "use search_context instead of crawling" rule only reaches agents that read AGENTS.md. Codegraph's `src/mcp/server-instructions.ts` is "the single source of truth for agent-facing tool guidance", sent in `initialize` and kept short because it is read every session.
- **Errors teach abandonment.** Codegraph house rule: `isError: true` is reserved for genuine malfunctions; "project not indexed, symbol not found" return a *success-shaped* response that carries the guidance, because agents that see errors early stop using the tool.
- **Phantom domains.** `apps/web`, `apps/api-gateway`, `packages/auth`, `packages/database` contain only an `AGENTS.md`, yet `MAP.md` advertises their "Key Capabilities / Exports" (e.g. `BaseRepository<T>`). An agent routed there will look for code that doesn't exist — or invent it.

## Context to load
- `packages/context-router/context_router/engine.py` — `search()` (from line ~486) and `_get_root_governance()` (~384)
- `packages/context-router/context_router/api.py` — `search_context()`
- `packages/context-router/context_router/mcp_server.py` — `__init__` (tools list), `handle_request`
- `packages/context-router/context_router/indexer.py` — `parse_frontmatter()`, `parse_agents_file()`, `render_markdown_map()`
- `packages/context-router/tests/test_engine.py`, `tests/test_mcp_server.py`
- `packages/agent-evals/agent_evals/gatekeeper.py` (to run the accuracy gate)

## Scope
0. **Baseline first.** Before changing code, run `python3 -c` (or a tiny script under `packages/context-router/scripts/measure_payload.py`) that calls `search_context()` for each item of `BENCHMARK_INTENTS` in `packages/agent-evals/agent_evals/datasets.py` and prints the average `len(synthesized_context)//4`. Record the number in the PR body.
1. **Root governance opt-in.** Add parameter `include_root_governance: bool = False` to `engine.search()` and `api.search_context()`. When `False`, omit the governance block from `synthesized_context` (keep the structured `root_governance` key out of the payload too). CLI `search` gets `--with-root` to turn it on (useful for web chats). The MCP tool never includes it.
2. **Planned domains.** Support frontmatter `status: planned` in domain `AGENTS.md`. Add it to the 4 domains above. Indexer stores it in `INDEX.json`; `MAP.md` shows `(planned — no code yet)` after the domain name and leaves the Exports column as `—`; search results for that domain start with `NOTE: this domain is planned; no implementation exists yet.`
3. **Tool surface.** Default `tools/list` = `search_context`, `get_domain_context`. Keep the others implemented; expose them only when env `CONTEXT_ROUTER_TOOLS=all`. Keep the existing resources.
4. **Server instructions.** Add `"instructions"` to the `initialize` result, ≤ 700 characters, e.g.: what the server indexes (domain rules in `AGENTS.md`, not source code), "call `search_context` with the task description before opening domain folders", "results are fresh — the index syncs on every call", "if nothing matches, read `MAP.md`". Keep it in one constant `SERVER_INSTRUCTIONS` at the top of `mcp_server.py`.
5. **Success-shaped guidance.** In `tools/call`: empty intent, unknown domain, and zero results return normal `content` text with guidance (e.g. `No domain matched "X". Known domains: ... Try get_domain_context with one of them.`) and **no** `isError`. Keep `isError: true` only in the generic `except` for real exceptions, and append `Retry once; if it fails again, fall back to MAP.md.`
6. **Output cap.** Cap `synthesized_context` at 6,000 characters (constant `MAX_CONTEXT_CHARS`); when cut, end with `[truncated — narrow with domain=<name>]`.
7. **Tests.** Extend `test_engine.py` / `test_mcp_server.py`: governance absent by default and present with the flag; default tools list has exactly 2 names, 6 with `CONTEXT_ROUTER_TOOLS=all`; `initialize` has `instructions`; unknown domain → no `isError`; planned domain note present; cap respected.
8. Re-run `make index-context` and commit `INDEX.json` + `MAP.md`.

## Out of scope
- Indexing source code (AIF-08). Changing ranking weights.

## Acceptance criteria
- [ ] Average payload tokens for the 8 intents is **≥ 20% lower** than the baseline from step 0 (print both numbers in the PR).
- [ ] `make eval-gate; echo $?` → 0 (top-1 accuracy still ≥ 90%).
- [ ] `make test-domain DOMAIN=packages/context-router 2>&1 | tail -n 5` → all pass.
- [ ] `grep -n "planned" MAP.md | wc -l` → 4.
- [ ] The JSON-RPC smoke test from AIF-06 shows exactly 2 tools and an `instructions` string in the `initialize` response.
- [ ] `make verify` → 0.

## Suggested model tier
mid (Sonnet-class). ~60 minutes.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-07-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-07-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-07: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
