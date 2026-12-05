---
title: Reference
nav_order: 6
---

# Reference

Look up any command, skill, agent, folder or word. `make check-docs` fails if a command, skill or agent exists but is missing from this page.

## Commands

Run every command from the repository root. `make help` prints the same list.

### Everyday

| Command | What it does |
|---|---|
| `make help` | Lists every command with one line of help. |
| `make verify` | Runs every check below. CI runs exactly this. It must pass before a merge. |
| `make test` | Runs the tests of every domain. |
| `make test-domain DOMAIN=packages/common` | Runs the tests of one domain. |
| `make lint` | Runs the linters of every domain. |
| `make type-check` | Runs the type checkers of every domain. |
| `make build` | Builds every domain that has a build step. |
| `make clean` | Deletes caches and build output. |
| `make tree` | Prints the folder structure. |

### Checks (all part of `make verify`)

| Command | What it checks |
|---|---|
| `make check-locks` | No two active plans lock the same file. Also compares plans with the lock registry on GitHub. |
| `make check-locks-diff` | Every file this branch changes is free of other plans' locks in the registry. |
| `make check-boundaries` | Packages never import apps, nobody imports another package's internals, and packages have no import cycles. |
| `make check-agent-docs` | `CLAUDE.md` and `GEMINI.md` only import `AGENTS.md`, and every skill and agent file has the right header. |
| `make check-context-budget` | The root `AGENTS.md` is under 5,000 bytes, and each domain `AGENTS.md` is under 2,500 bytes. |
| `make check-index` | `INDEX.json` and `MAP.md` match the `AGENTS.md` files. If not, run `make index-context` and commit both files. |
| `make check-docs` | This guide only names real commands and files, and names every command, skill and agent. |
| `make check-knowledge` | Every lesson in `docs/knowledge/lessons-learned.md` has a date and names the check that enforces it. |
| `make check-template` | Every tracked file is in exactly 1 group (`shared`, `starter`, `example`, `history`) of `.ai/template-sync/files.json`. Prints `SKIP` in a product repository (`template` set in `.ai/template-sync/project.json`). |
| `make check-pr-template-sync` | `.github/pull_request_template.md` is an exact copy of `.ai/templates/06-pull-request.md`. |
| `make cycles` | No import cycles in code, using CodeGraph. Skips when CodeGraph is not installed. |
| `make check-mcp-configs` | Each editor's MCP config matches `.ai/mcp/servers.json`. |
| `make eval-gate` | The context search still finds the right rules for every test question. |

### File locks

| Command | What it does |
|---|---|
| `make lock-acquire PLAN=PLAN-AIF-NN-01` | Writes the plan's file locks to GitHub (`refs/ai-locks/*`), so agents on other branches see them. |
| `make lock-release PLAN=PLAN-AIF-NN-01` | Removes those locks when the plan is done or abandoned. |
| `make locks` | Lists every lock in the registry, with its owner and whether its lease is live or expired. |
| `make unlock PLAN=<id>` | Human only: removes a plan's locks by hand. A live lock needs `FORCE=1` and the plan id typed in. |
| `make agent-heartbeat` | Renews the lease of every lock of the current plan (`AI_PLAN_ID`). |
| `make lock-adopt` | Writes registry locks for plans already `in_progress` on any branch. Never takes another plan's lock. |
| `make agent-start ISSUE=<n>` | Creates one worktree, branch, plan and set of locks for an issue; rolls everything back on failure. |
| `make agent-finish PLAN=<id>` | Closes the plan, releases its locks and removes its worktree once the work is merged. |

### Finding the right rules (context)

| Command | What it does |
|---|---|
| `make search-context INTENT="add a login page"` | Finds the rules that matter for a task, in plain words. |
| `make index-context` | Rebuilds the search index, `INDEX.json` and `MAP.md` after an `AGENTS.md` changes. The pre-commit hook does this for you if you ran `make install-hooks`; `make verify` fails if you forget. |
| `make sync-context` | Updates the index only for the `AGENTS.md` files that changed. |
| `make watch-context` | Keeps the index up to date while you edit. |
| `make context DOMAIN=packages/auth` | Prints every file of one domain as one block of text, for pasting into a chat. |
| `make context-budget DOMAIN=packages/auth` | Estimates how many tokens a domain costs to read. |
| `make web-context` | Prints `AGENTS.md` and the architecture rules, for a web chat that cannot read the repository. |

### Search quality (evals)

| Command | What it does |
|---|---|
| `make eval` | Runs the full benchmark and prints the scores. |
| `make eval-gate` | Fails if the score drops below the threshold or any known question gets worse. |
| `make eval-accept` | Saves the current results as the new baseline. Commit it with a note that says why. |
| `make eval-agents` | Plans a real-agent A/B run (with vs without our context layers) and prints the maximum spend. Runs agents only with `CONFIRM=1`. |

### Code intelligence (optional, needs CodeGraph)

| Command | What it does |
|---|---|
| `make code-index` | Builds the CodeGraph index in `.codegraph/` (not committed). |
| `make affected` | Lists the files and tests that a change affects. |
| `make test-affected` | Runs only the tests a change affects. |

### Pull requests and the nightly run

| Command | What it does |
|---|---|
| `make check-pr-body BODY=<file> [BRANCH=<head branch>]` | Checks a PR body against the template: required sections and footer. The first line is `Closes #<n>`; with `BRANCH=template/update` it may be `Template release: v<version>`. |
| `make review-score FINDINGS=<file>` | Scores one review round and prints the readiness score and a verdict. |
| `make review-loop-next STATE=<file>` | Prints the next step of the review loop: fix, back to the implementer, ready or stop. |
| `make review-calibration` | Writes a report of false-positive and missed review findings from reactions on merged PRs. |
| `make nightly-queue` | Prints which `ready` issues the nightly run picks, in order, and why the rest wait. |
| `make release-check` | Before a release: fails unless every workflow run of the `origin/master` HEAD commit is green and `make check-template` passes. Needs `gh`; not part of `make verify`. |

### Setup (once per clone)

| Command | What it does |
|---|---|
| `make install-hooks` | Turns on the git pre-commit check. |
| `make install-agents` | Writes the MCP tool config for Claude Code, Cursor and Gemini from `.ai/mcp/servers.json`. |
| `make onboard NAME=<name> OWNER=<owner> DESCRIPTION="..." PREFIX=<PREFIX> [PREVIEW=1]` | Once, in a new copy of the template: deletes the example domains and the template history, writes your identity into the shared and starter files and `.ai/template-sync/project.json`, resets the changelog and the product eval questions, then runs `make index-context`, `make eval-accept` and `make verify` and prints the host steps. Needs a clean tree. `PREVIEW=1` prints the plan and changes nothing. A second run reports "already onboarded". |
| `make template-update [DRY_RUN=1] [TEMPLATE_URL=<url or path>]` | In a product repository: fetches the template release tags into `refs/template/*`, picks the highest release above the one in `.ai/template-sync/project.json`, and merges each shared file three ways (local changes kept; conflicts, manual changes from the release notes and kept-deleted files listed first). `DRY_RUN=1` prints the plan and changes nothing. Without it: 1 commit with the trailer `Template-Update: <version>` on branch `template/update`, pushed with `--force-with-lease`, and 1 pull request opened or refreshed. It never merges, and stops when the branch holds a human commit. Prints "up to date with <version>" when no newer release exists. Needs a clean tree. |

## Skills

A skill is a step-by-step playbook in `.ai/skills/<name>/SKILL.md`. Agents load one only when the task needs it. You can also name one: "run the `review-pr` skill on PR 42".

### Entry points (start here)

| Skill | Use it when you have… | It produces |
|---|---|---|
| `product-pipeline` | a new idea or problem | an Epic ready for the Product Owner gate |
| `tech-design` | an approved Epic | a Spec, ADRs and issues, ready for the Architect gate |
| `write-issue` | a slice, a bug report or a small request | a GitHub issue an agent can carry out alone |
| `implement-issue` | an issue with the `ready` label | a plan, tests, code and a pull request |
| `review-pr` | a pull request or a diff | APPROVE-RECOMMENDED or CHANGES-REQUESTED, with findings |
| `pr-lifecycle` | an open pull request | green CI and an answer to every comment |
| `debug-rca` | a bug, an incident or red CI | a reproduction test, a fix, an RCA and a lesson |
| `triage-issues` | a backlog to groom | a proposed `ready` list and order |
| `tech-debt-audit` | a domain to check | a scored health report and proposed issues |
| `release` | merged work to ship | a changelog PR and a draft GitHub release |
| `review-loop` | a PR opened by an agent | review rounds by an independent reviewer until it is ready or needs a human |
| `nightly-run` | a scheduled, unsupervised run | the queue's issues implemented, reviewed and left for a human to merge |

### Building blocks (used by the entry points)

| Skill | What it does |
|---|---|
| `discovery` | Writes the problem brief: problem, evidence, users, cost of doing nothing, metrics. No technical words. |
| `shape` | Sets the time budget, sketches 2–3 rough solutions, lists traps and non-goals, and recommends one. |
| `behaviors` | Turns the chosen solution into locked Given / When / Then scenarios. |
| `review-panel` | Attacks a document or change with six fixed critics, then merges their findings by severity. |
| `test-validation` | The rules for good tests: from scenarios, isolated, repeatable, and proven able to fail. |
| `architecture-standards` | The architecture rules: dependency direction, public contracts, no cycles, typed boundaries. |
| `git-workflow` | Safe git: branch from fresh `master`, small commits, rebase, careful push. |

Two shared files apply to every skill: [CONVENTIONS.md](https://github.com/matheuscardhosoo/ai-first-monorepo/blob/master/.ai/skills/CONVENTIONS.md) (tiers, journals, gates, writing style) and [GITHUB.md](https://github.com/matheuscardhosoo/ai-first-monorepo/blob/master/.ai/skills/GITHUB.md) (human-only actions, GitHub commands).

## Agents

An agent is a role with its own model tier, defined in `.claude/agents/<name>.md`. Each role runs one skill.

| Agent | Skill | Model tier | Why that tier |
|---|---|---|---|
| `product-manager` | `discovery` | top | open questions need deep reasoning |
| `staff-architect` | `tech-design` | top | trade-offs, failure modes and security |
| `senior-engineer` | `implement-issue` | small | follows a clear, approved plan |
| `qa-engineer` | `test-validation` | small | tests come straight from scenarios |
| `gatekeeper` | `review-pr` | top | finds what the author missed |
| `sre-healer` | `debug-rca` | mid | reads logs, then reasons about causes |
| `evaluator` | `tech-debt-audit` | small | pattern matching against known rules |

## Folders

| Folder | What lives there |
|---|---|
| `apps/` | Things you deploy. May use `packages/`. |
| `packages/` | Shared code. Never uses `apps/`. Only through public contracts. |
| `docs/epics/` | Business definitions (why and what). Status `product_approved` opens the next stage. |
| `docs/specs/` | Technical designs (how). Status `tech_approved` opens the next stage. |
| `docs/plans/` | One plan per task, with its file locks. Status `in_progress` means "files locked". |
| `docs/adr/` | Architecture Decision Records: one important decision each, with its reasons. |
| `docs/rca/` | Root-cause analyses of bugs and incidents. |
| `docs/evals/` | Health audits of domains. |
| `docs/knowledge/` | Lessons learned, each tied to the check that enforces it. |
| `docs/guide/` | This guide. |
| `.ai/templates/` | Blank Epic, Spec, Plan, RCA and Eval documents. |
| `.ai/scripts/` | The check scripts behind `make verify`. |
| `.ai/mcp/` | The one list of agent tools (MCP servers). |

## Status values

| Document | Values, in order |
|---|---|
| Epic | `draft` → `product_grilling` → `product_approved` → `in_execution` → `completed` (or `cancelled`) |
| Spec | `draft` → `tech_grilling` → `tech_approved` → `implemented` (or `superseded`) |
| Plan | `pending` → `in_progress` → `completed` (or `failed`, `rolled_back`) |

## GitHub labels

| Label | Meaning |
|---|---|
| `ready` | A human approved this issue. An agent may start. **Only humans add it.** |
| `ai-first` | Part of the AI-first process. |
| `bug` | Something is broken. Use `debug-rca`. |
| `design` | Needs a design (Spec) before code. |
| `evals` | About the search quality measurements. |
| `size:S`, `size:M`, `size:L` | Rough size of the task. |

## Words

| Word | Meaning |
|---|---|
| **Acceptance scenario** | A Given / When / Then example that says what "done" looks like. Tests are written from it. |
| **ADR** | Architecture Decision Record. One page: the decision, its context, and the options not taken. |
| **Appetite** | How much time the work is worth: a small batch (max 2 weeks) or a big batch (max 6 weeks). |
| **Circuit breaker** | The rule that stops an agent after 2 failed attempts on the same failure. |
| **Context router** | The search tool that finds the right `AGENTS.md` rules for a task. |
| **Domain** | One folder in `apps/` or `packages/`, with its own `AGENTS.md`. |
| **Epic** | The business definition of a piece of work. No technical detail. |
| **Gate** | A check that must pass, or an approval that must exist, before the next stage. |
| **Lock** | A claim on a file, written in a plan, so that no other agent edits it at the same time. |
| **MCP** | Model Context Protocol: the standard way to give an agent extra tools. |
| **Plan** | A short file listing what an agent will do and which files it locks. |
| **Public contract** | The only file other code may import from a package (`index.ts`, `__init__.py`, `api.go`). |
| **RCA** | Root-Cause Analysis. Why a bug happened, found by asking "why?" five times. |
| **Run journal** | The list at the end of a document with one line per step. Lets a new session continue. |
| **Slice** | A thin piece of a Spec that works end to end. One slice becomes one issue. |
| **Spec** | The technical design of an approved Epic. |
| **Tier (work)** | The size of a request: trivial, simple, medium or complex. It picks the process. |
| **Tier (model)** | The class of AI model: top, mid or small. It is picked by how hard the job is. |
