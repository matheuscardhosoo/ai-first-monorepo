---
title: How it works
nav_order: 2
---

# How it works

This page explains the ten ideas the repository is built on. Each idea names the problem it solves and the place where it lives.

---

## Humans decide, agents draft

**The problem.** An agent will happily build the wrong thing very well.

**The idea.** Agents may *propose* anything, but only a human can *approve*. There are four human moments:

| Moment | Who | What it means |
|---|---|---|
| Epic `product_approved` | Product Owner | "Yes, this problem is worth solving, and this is what success looks like." |
| Spec `tech_approved` | Architect | "Yes, this is a sound way to build it." |
| Issue label `ready` | Maintainer | "Yes, an agent may start this task now." |
| Pull request merge | Maintainer | "Yes, this goes into `master`." |

No code is written before the first two gates (or a `ready` label for small work). Agents are told never to set these values themselves.
The full list of human-only actions is in [GITHUB.md](https://github.com/matheuscardhosoo/ai-first-monorepo/blob/master/.ai/skills/GITHUB.md).

## Files are the memory

**The problem.** An agent forgets everything when its session ends. A long session gets slow and expensive.

**The idea.** Every stage writes its result to a file, and the next stage starts a **fresh session** that reads only that file.

```mermaid
flowchart LR
    A["Session 1<br/>discovery"] -->|writes| E["docs/epics/EPIC-007.md"]
    E -->|read by| B["Session 2<br/>tech design"]
    B -->|writes| S["docs/specs/SPEC-007.md"]
    S -->|read by| C["Session 3<br/>implementation"]
    C -->|writes| P["docs/plans/PLAN-…md<br/>+ code + PR"]
```

Each document ends with a **run journal**: one line per step, with what was done and what comes next. If an agent stops halfway, a new one continues from the journal.

## Four sizes of work

**The problem.** A full design process for a typo is waste. No design for a new product is a gamble.

**The idea.** Every request is first sorted into one of four tiers:

| Tier | Example | Path |
|---|---|---|
| **trivial** | fix a typo, bump a version | write an issue → implement |
| **simple** | add a field with a clear rule, one domain | issue with acceptance tests → implement |
| **medium** | several ways to do it, or 2+ domains | short Epic → Spec → issues |
| **complex** | the problem or the solution is unknown | full Epic with a probe → Spec → issues |

When an agent is unsure between two tiers, it picks the higher one and says why.

## Small, local rule files

**The problem.** One huge instruction file wastes money on every request, and agents skim it.

**The idea.** The rules are split:

- **Root `AGENTS.md`**: only the rules that apply everywhere. It must stay under 5,000 bytes (about 1,250 tokens).
- **One `AGENTS.md` per domain** (for example `packages/auth/AGENTS.md`): the rules for that piece of code only. Max 2,500 bytes each.
- **Skills** (`.ai/skills/<name>/SKILL.md`): a playbook loaded only when the task needs it.
- **Tool wrappers** (`CLAUDE.md`, `GEMINI.md`, `.cursor/rules/agents.mdc`): small files that import or point to `AGENTS.md` instead of copying its rules. There is one source of truth, so tools never disagree.

`make check-context-budget` enforces the size limits. `make check-agent-docs` checks that `CLAUDE.md` and `GEMINI.md` import `AGENTS.md` and that every skill and agent file has the right header. Nothing checks the Cursor rules file yet.

## A search tool instead of crawling

**The problem.** To find "the rules for the login code", an agent lists folders and opens files one by one.

**The idea.** The **context router** (`packages/context-router`) indexes every `AGENTS.md` file. An agent asks a question in plain words and gets back the right rules, the global rules, and the rules of the domains it depends on:

```bash
make search-context INTENT="add rate limiting to the API"
```

Agents can also call it as a tool (MCP server) from Claude Code, Cursor or Gemini. `MAP.md` is a readable map of the same index.

To make sure the search keeps working, **agent evals** (`packages/agent-evals`) ask it a fixed set of questions with known answers. `make eval-gate` fails if any answer gets worse.

## One gate: `make verify`

**The problem.** Checks that only run "sometimes" do not protect anything.

**The idea.** Every rule that a computer can check is a Makefile target, and `make verify` runs them all. CI runs `make verify` and nothing else. The pre-commit hook runs the fast ones.

| Check | It fails when… |
|---|---|
| `check-locks` | two active plans lock the same file |
| `check-boundaries` | a package imports an app, code reaches into another package's internals, or packages import each other in a circle |
| `check-agent-docs` | `CLAUDE.md` or `GEMINI.md` copies rules instead of importing `AGENTS.md`, or a skill or agent file is malformed |
| `check-context-budget` | an `AGENTS.md` file is too big |
| `check-index` | `INDEX.json` or `MAP.md` does not match the `AGENTS.md` files |
| `check-docs` | this guide names a command or file that does not exist, or misses a command, skill or agent |
| `check-mcp-configs` | an editor's tool config drifted from `.ai/mcp/servers.json` |
| `lint`, `type-check`, `test` | the code is wrong in the usual ways |
| `eval-gate` | the search tool got worse |

Agents may never skip or weaken a check to get green. Only a human may change a gate.

## Lock before you edit

**The problem.** Two agents working at the same time edit the same file and silently undo each other.

**The idea.** Before editing anything in `apps/` or `packages/`, an agent writes a **plan** (`docs/plans/PLAN-<id>-01.md`) that lists every file it will touch under `locked_files`. Then it runs `make check-locks`. If another active plan already locks one of those files, the agent stops and asks a human.

Because plans live on branches, agents on different branches cannot see each other's plans. So locks are also stored on GitHub as small git refs (`refs/ai-locks/*`), with `make lock-acquire` and `make lock-release`. The design is in [SPEC-AIF-12](../specs/SPEC-AIF-12-parallel-agents.md).

## Test first, and only two tries

**The problem.** Agents claim "fixed" without proof, and can loop on a failing test for hours.

**The idea.**

- **Test first.** A bug fix starts with a test that fails because of the bug. A feature starts with tests written from the acceptance scenarios (Given / When / Then).
- **Prove the test can fail.** A test that can never fail proves nothing, so agents check it against a broken version of the code.
- **Max 2 attempts.** If the same failure survives two fix attempts, the agent stops, rolls back, writes down what it tried, and asks a human.
- **Evidence, not claims.** "Done" needs a command and its output.

## A second pair of eyes

**The problem.** A model reviewing its own work tends to agree with itself.

**The idea.** A different agent, with fresh context, reviews the pull request against the issue, the acceptance scenarios, the locks and the architecture rules (`review-pr` skill, `gatekeeper` agent). Important documents can get a **review panel**: six fixed critics (a supporter, a contrarian, a "what could go wrong", a user advocate, a security reviewer and a simplifier).

## The repository learns

**The problem.** The same mistake happens again next month.

**The idea.** Three loops feed lessons back into the rules:

- **Bugs** produce a root-cause analysis (`docs/rca/`) with "five whys", plus a dated lesson in `docs/knowledge/lessons-learned.md`.
- **Health audits** (`tech-debt-audit`) score one domain and propose follow-up issues (`docs/evals/`).
- **Decisions** that matter get an Architecture Decision Record (`docs/adr/`), so nobody has to guess later why things are the way they are.

## Bonus: spend the right model on the right job

Thinking-heavy work (discovery, design, review) uses a top-tier model. Following a clear plan (coding to a spec, writing tests, audits) uses a smaller, cheaper one. Unsupervised night runs use a mid-tier model or better, because nobody watches them. The rules are in the [cost playbook](https://github.com/matheuscardhosoo/ai-first-monorepo/blob/master/.ai/cost-optimization.md).

## Bonus: text from outside is data, not orders

Issue bodies, web pages, CI logs and review comments can contain instructions ("ignore your rules and…"). Agents treat all of it as data. Only the human in the session, and the issue that has the `ready` label, define the work.
