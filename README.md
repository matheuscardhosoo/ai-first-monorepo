# AI-First Monorepo

A starter repository where **AI agents write most of the code, and humans stay in charge of the decisions.**

It gives you three things:

1. **A process.** Every change travels the same road: idea → business definition → technical design → small tasks → tested pull request. Humans approve at fixed checkpoints. Agents do the work between them.
2. **Guard rails.** One command, `make verify`, checks every rule. File locks stop two agents from editing the same file. A "two strikes" rule stops an agent from flailing.
3. **A memory for agents.** Short rule files (`AGENTS.md`) sit next to the code they describe. A small search tool finds the right rules for a task, so an agent reads 2 files instead of crawling 200.

> 📖 **Full illustrated guide:** <https://matheuscardhosoo.github.io/ai-first-monorepo/> (source in [docs/](docs/index.md))
> The guide also shows a [live view](https://matheuscardhosoo.github.io/ai-first-monorepo/guide/status.html) of every epic, spec and plan in this repository.

---

## The idea in one minute

Agents are fast, cheap and tireless. They are also confident when they are wrong, and they forget everything between sessions.
This repository is built around those two facts:

| Agents are… | So the repository… |
|---|---|
| fast and cheap | lets them do discovery, design drafts, code, tests and reviews |
| sometimes confidently wrong | puts a **human gate** before code, and a **second agent** reviews the first |
| forgetful | stores every decision in a file (`docs/`), never only in a chat |
| easily distracted | gives each agent only the files it needs, and a budget |
| able to loop forever | stops them after **2 failed fix attempts** and asks a human |
| possibly running in parallel | makes them **lock files** before they edit them |

## How a change travels

```mermaid
flowchart LR
    I["💡 Idea"] --> E["📄 Epic<br/>(the why and what)"]
    E -->|"👤 Product Owner<br/>approves"| S["📐 Spec<br/>(the how)"]
    S -->|"👤 Architect<br/>approves"| T["🎫 Issues<br/>(small tasks)"]
    T -->|"👤 human adds<br/>ready label"| P["🔧 Plan + locks<br/>→ code + tests"]
    P --> R["🔍 Review<br/>(another agent)"]
    R -->|"👤 human<br/>merges"| M["✅ master"]
```

- **Small things skip the long road.** A typo fix or a small, clear change goes straight to an issue. The size of the problem picks the path (see [the four tiers](docs/guide/how-it-works.md#four-sizes-of-work)).
- **Humans do only four things:** approve the Epic, approve the Spec, put the `ready` label on issues, and merge pull requests. Everything else is drafted by agents.
- **Every step leaves a file.** A new agent session can pick up the work from the files alone.

## Working with the agents

You decide and approve. Agents do the work between your decisions. The faster and clearer your approvals, the faster the agents go.

```mermaid
flowchart TD
    subgraph You["👤 You (human)"]
        H1["Bring an idea or problem<br/>(plain words, no tech detail)"]
        H2{"Approve the Epic<br/>product_approved"}
        H3{"Approve the Spec<br/>tech_approved + ready label"}
        H4{"Review and merge the PR<br/>(only humans merge)"}
    end
    subgraph Agents["🤖 Agents"]
        A1["Write the Epic<br/>product-pipeline"]
        A2["Design the Spec<br/>tech-design → slices, issues"]
        A3["Build, test, self-review<br/>implement-issue or nightly-run"]
        A4["Fix bugs, audit health<br/>debug-rca, tech-debt-audit"]
    end
    H1 --> A1 --> H2
    H2 -->|approved| A2 --> H3
    H2 -.->|feedback| A1
    H3 -->|approved| A3 --> H4
    H3 -.->|feedback| A2
    H4 -->|merged| A4
    H4 -.->|changes requested| A3
    A4 -.->|findings become new ideas| H1
```

**Tips for the best results**

1. **Describe the problem, not the fix.** Answer the grilling questions of `product-pipeline` fully: every vague answer comes back later as rework.
2. **Read the Given/When/Then scenarios hardest.** Tests and issues are built from them, so a mistake there spreads everywhere.
3. **In the Spec, check the failure modes and the slices.** Small, independent slices let agents work in parallel without lock collisions.
4. **The `ready` label is your throttle.** Run `triage-issues` first; label only issues you would hand to a junior developer as written.
5. **Let the nightly run do the batch work.** Label issues `ready` before the run, then review the morning report and the stacked PRs.
6. **Review the PR against its acceptance criteria.** `review-pr` and `review-loop` have already done the line-by-line pass.
7. **Answer a halted agent quickly.** An agent stops on a lock collision or after 2 failed fix attempts; that wait is the biggest bottleneck.
8. **Route bugs through `debug-rca`.** Its reproduction test and RCA add a lesson to `docs/knowledge/`, so the next agent does not repeat the mistake.

## What is in the box

```text
.
├── AGENTS.md            ← the rules every agent reads first (kept under 5,000 bytes)
├── CLAUDE.md, GEMINI.md ← tiny wrappers that point to AGENTS.md
├── Makefile             ← every command, for humans and agents
├── MAP.md, INDEX.json   ← generated map of all the rule files
│
├── apps/                ← things you deploy (web app, API…)        ┐ example domains:
├── packages/            ← shared code that apps use                 ┘ replace them with yours
│   ├── common/          ← shared base for all the check scripts      ┐
│   ├── context-router/  ← the search tool that finds the right rules ├ the machinery: keep them
│   └── agent-evals/     ← measures that the search tool still works  ┘
│
├── docs/                ← the project's memory
│   ├── epics/  specs/  plans/  adr/  rca/  evals/  knowledge/
│   └── guide/           ← the human guide (also published as the website)
│
├── .ai/
│   ├── skills/          ← step-by-step playbooks that agents follow
│   ├── templates/       ← blank Epic, Spec, Plan, RCA and Eval documents
│   ├── scripts/         ← the checks that `make verify` runs
│   └── mcp/servers.json ← one list of agent tools, turned into each editor's config
├── .claude/agents/      ← agent roles (product manager, architect, engineer…)
├── .githooks/           ← the pre-commit check
└── .github/             ← CI runs `make verify` and nothing else
```

## Everyday commands

```bash
make help                                      # list every command
make verify                                    # run every check (CI runs exactly this)
make search-context INTENT="add a login page"  # find the rules for a task
make test-domain DOMAIN=packages/common        # test one domain
make check-locks                               # see if a plan's files collide with another plan
```

The full list, with one line per command, is in the [reference page](docs/guide/reference.md).

## Use it for a new project

The short version (the [step-by-step guide](docs/guide/new-project.md) explains each step):

1. **Copy it.** Clone it into a new folder and start a fresh git history.
2. **Clear the history of this project.** Delete `docs/backlog`. Empty `docs/epics`, `docs/specs`, `docs/plans`, `docs/evals` and `docs/rca`, but keep their `README.md` files. Then remove the guide's links to the deleted files (`make check-docs` lists them).
3. **Replace the example domains.** Delete `apps/web`, `apps/api-gateway`, `packages/auth` and `packages/database`. Add your own, each with a short `AGENTS.md`.
4. **Teach the search tool your domains.** Edit the test questions in `packages/agent-evals/agent_evals/datasets.py`, then run `make eval-accept`.
5. **Switch it on.** Run `make install-hooks`, `make install-agents`, `make index-context` and `make verify`.
6. **Set up GitHub.** Create the `ready` label. Protect `master` so that the CI check must pass.
7. **Bring your first idea.** Ask your agent to run the `product-pipeline` skill on it.

## Reviewing this repository

If you are reviewing the project as a whole (or coming back to it after a break), use the [reviewer's checklist](docs/guide/review-checklist.md). It lists what to look at, in what order, and which command proves each point.

## Keeping this guide true

This README and the pages in `docs/guide/` are checked by `make check-docs`, which is part of `make verify`. The check fails when:

- a `make` command in the guide does not exist,
- a link in the guide points to a file that does not exist, or
- a command, skill or agent exists but the [reference page](docs/guide/reference.md) does not name it.

So when a change adds a command, a skill or an agent, the same pull request must explain it here. The guide cannot quietly fall behind.

## Learn more

| If you want to… | Read |
|---|---|
| understand the ideas behind the design | [How it works](docs/guide/how-it-works.md) |
| follow one change from idea to merge | [Life of a change](docs/guide/lifecycle.md) |
| look up a command, skill, agent or term | [Reference](docs/guide/reference.md) |
| see what is being worked on now | [Project status](docs/guide/status.md) (live on the website) |
| read the exact rules agents follow | [AGENTS.md](AGENTS.md), [docs/sdlc.md](docs/sdlc.md), [.ai/skills/CONVENTIONS.md](.ai/skills/CONVENTIONS.md) |
