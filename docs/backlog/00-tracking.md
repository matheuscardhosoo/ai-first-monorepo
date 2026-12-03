## Summary

A review of this repo side by side with [colbymchenry/codegraph](https://github.com/colbymchenry/codegraph) (a mature, measurement-driven MCP code-intelligence tool with the same "make agents fast and cheap" goal). This issue is the index; each child issue is **self-contained** and written so a smaller model (Sonnet/Haiku-class, Gemini Flash, etc.) can execute it without extra context.

### What this repo already does well
- A clear SDLC state machine with human gates (Epic → Spec → Plan), artifact-based hand-off between isolated sessions, and an anti-flailing rule (max 2 fix attempts).
- Distributed `AGENTS.md` per domain plus a zero-dependency retrieval layer (`packages/context-router`) with CLI + MCP + Makefile entry points.
- Structured, JSON-only validators (`packages/common/agentic_validator.py`) — exactly the right output shape for agents.

### Main gaps found (evidence in each issue)
1. **Gates don't gate.** `make lint/type-check/test/build` end every command with `|| true`; `make check-locks` swallows its own exit code; `check-boundaries.py` / `check-locks.py` aren't wired anywhere. CI can never go red.
2. **Instruction duplication = token waste + drift.** `CLAUDE.md` is a byte-identical copy of `AGENTS.md` (~2.4k tokens), `guidelines.md` already diverged, model names are stale (Claude 3.5/3.7, GPT-4o, o1).
3. **Skills and MCP config aren't in formats agents load natively.** `.ai/skills/*.md` have no frontmatter; `.ai/mcp/servers.json` is read by no agent.
4. **Retrieval covers docs only, not code.** context-router indexes `AGENTS.md` sections; there is no symbol/call graph, impact analysis or affected-tests selection. CodeGraph (MIT) provides exactly this.
5. **Evals measure a simulation, and some numbers are constants.** `hours_saved_per_sprint` is hard-coded (200 tasks × 2 min); the "raw traversal" baseline isn't an agent; 8 intents = 1 per domain. CodeGraph's discipline: real headless agent A/B, ≥2 runs/arm, report ranges, golden regression gate.
6. **Parallel-agent locks live in git-tracked files**, so agents on different branches/worktrees can't see each other's locks.
7. **The pre-commit hook never runs**: `make install-hooks` points `core.hooksPath` at `.ai/scripts/`, which has no file named `pre-commit`.

### Codegraph principles worth adopting (cited in child issues)
- *One canonical instructions file; per-tool files are thin `@import` wrappers.* Their `CLAUDE.md` is 735 bytes and imports `AGENTS.md`; root `AGENTS.md` has an explicit byte budget, long content moves to nested docs.
- *Adapt the tool to the agent, don't try to change the agent.* Wording in descriptions is low-salience; blanket Read-deny hooks were A/B-tested and **regressed** tool calls ~2× — improve tool output sufficiency instead.
- *Fewer, stronger tools.* They cut the MCP surface to a single default tool; more tools = more mis-picks and more tokens per session.
- *Errors teach abandonment.* Expected conditions (not indexed, not found) return success-shaped guidance, never `isError`.
- *Measure, don't assert.* Floor model for evals, n≥2 per arm, contamination checks, never update a golden file to make a failure go away.

## Before starting
Commit and push the local work-in-progress first: `.ai/scripts/{check-locks,check-boundaries,base_validator}.py`, `packages/common/{__init__,agentic_validator}.py`, and the edits to `gatekeeper.py` / `INDEX.json`. Several issues build on those files, and agents only see what is on GitHub.

## Execution order

| Order | ID | Title | Depends on | Suggested executor |
|---|---|---|---|---|
| 1 | AIF-01 | Agent-executable issue protocol (template + `implement-issue` skill) | — | mid-tier (Sonnet) |
| 2 | AIF-02 | Make quality gates actually fail (Makefile, check-locks, boundaries, CI) | AIF-01 | mid-tier |
| 3 | AIF-03 | Single source of truth for agent instructions | AIF-02 | small (Haiku/Flash) |
| 4 | AIF-04 | Slim root `AGENTS.md` under a token budget + budget check | AIF-03 | mid-tier |
| 5 | AIF-05 | Convert skills to native Agent Skills format | AIF-03 | small |
| 6 | AIF-06 | Real MCP wiring generated from one config | AIF-02 | mid-tier |
| 7 | AIF-07 | context-router response hygiene (no duplicate governance, success-shaped errors, fewer tools) | AIF-02 | mid-tier |
| 8 | AIF-08 | Adopt CodeGraph as the code-intelligence layer | AIF-06 | mid-tier |
| 9 | AIF-09 | Honest retrieval evals: no constant ROI numbers, harder dataset, golden regression gate | AIF-07 | mid-tier |
| 10 | AIF-10 | Real agent A/B harness (headless Claude Code, ≥2 runs/arm) | AIF-06, AIF-09 | mid-tier to build, frontier to review |
| 11 | AIF-11 | Fix the git pre-commit hook (never runs) + soft Claude Code hooks | AIF-02 | small |
| 12 | AIF-12 | [Design] Parallel agents via git worktrees + cross-branch lock registry (spec only) | AIF-02 | frontier (design) |
| 13 | AIF-13 | Knowledge loop with evidence + CHANGELOG | AIF-04, AIF-09 | small |

Each issue is one PR. Run them **one at a time, in order** — the current lock system can't see locks on other branches (that is what AIF-12 designs a fix for). After AIF-10 lands, run it with `ARMS="none router router+codegraph"` and decide whether to flip codegraph to `default: true` (AIF-08).

## How to hand an issue to an agent

Paste this into a fresh session at the repo root (replace `<N>`):

```
You are implementing GitHub issue #<N> of matheuscardhosoo/ai-first-monorepo.
Fetch it with: gh issue view <N> --comments
Follow the "How to execute this issue" section at the bottom of the issue exactly.
Load only the files listed under "Context to load". Stop and comment on the issue if any acceptance criterion cannot be met after 2 attempts.
```
