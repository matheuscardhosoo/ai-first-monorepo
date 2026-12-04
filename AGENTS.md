# AGENTS.md — canonical agent rules

AI-native polyglot monorepo (TypeScript, Python, Go, Rust). `apps/` hold deployables. `packages/` hold shared domains. `docs/` holds epics, specs, plans, ADRs and RCAs.

## Commands (root Makefile only)
```bash
make help                              # list targets
make verify                            # run every gate (CI runs this)
make check-locks                       # audit docs/plans/ for lock collisions
make lint | type-check | test | build  # run across all domains
make test-domain DOMAIN=packages/auth  # one domain
make context DOMAIN=<d>                # pack a domain into text
make context-budget DOMAIN=<d>         # estimate tokens
make index-context                     # refresh INDEX.json and MAP.md
make search-context INTENT="query"     # find the right domain rules
make install-hooks                     # run once after cloning
make install-agents                    # after cloning, or after editing .ai/mcp/servers.json
```

## Hard rules
1. `apps/` may import `packages/`. packages/ must NEVER import apps/.
2. Packages interact only through public contracts (`index.ts`, `api.go`, `__init__.py`). No deep imports.
3. No circular dependencies between packages.
4. Write code, comments, docs and commit messages in English.
5. Use strict typing at domain boundaries. No `any`, no untyped dicts.
6. Write no code until humans sign off, in this order: the Product Owner approves the Epic (`product_approved`), then the architect approves the Spec (`tech_approved`). A GitHub issue a human labelled `ready` also counts.
7. Before editing `apps/` or `packages/`: write `docs/plans/PLAN-*.md` with `locked_files`, then run `make check-locks`. On a collision, halt and ask a human. Set the plan to `completed` or `failed` when done.
8. Fix a bug test-first: write the failing reproduction test before the fix.
9. Make max 2 fix attempts on a failing test. Then stop, roll back, and ask a human.
10. Bound output: `cmd 2>&1 | tail -n 50`. Read line ranges for files over 300 lines.
11. Trace every change to an approved Epic/Spec or `ready` issue.
12. Every PR adds one line under `## [Unreleased]` in CHANGELOG.md.
13. Before saying something is fixed, re-run the exact reproduction; check `grep -m1 '^## \[' CHANGELOG.md` and `git log -1` to tell released vs merged vs in progress.

## Where to look
- Domain rules: `<domain>/AGENTS.md`. Do not crawl the repo. Find the domain with `make search-context INTENT="..."` or `MAP.md`.
- SDLC flow, skills table and lock procedure: `docs/sdlc.md`.
- Skills and conventions: `.ai/skills/` (`CONVENTIONS.md` first; `GITHUB.md` before any `gh` command or push). Cost rules: `.ai/cost-optimization.md`.

## Navigation
- Rules/conventions for a domain → `search_context` (MCP) or `make search-context INTENT="..."`.
- Code (where/how/flow/impact) → if `.codegraph/` exists: `codegraph_explore` (MCP) or `codegraph explore "<symbols or question>"`; trust its output, don't re-grep it.
- Which tests to run for your diff → `make test-affected`.

## Model tiers
Frontier tier for skills 01/02/05. Small tier for 03/04/07 and background subagents. Mid tier or higher for unsupervised (nightly) runs. See `.ai/cost-optimization.md`.
