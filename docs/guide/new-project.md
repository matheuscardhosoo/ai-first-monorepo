---
title: Use it for a new project
nav_order: 4
---

# Use it for a new project

This page takes you from an empty folder to your first approved idea. Plan about 1 hour.

## What you need

- `git`, `make` and Python 3.9 or newer.
- The GitHub CLI (`gh`), signed in with `gh auth login`.
- A coding agent that reads `AGENTS.md` (Claude Code, Cursor, Gemini CLI, Codex and others).
- For the full gate locally: `ruff`, `mypy` and `pytest` (`python3 -m pip install ruff mypy pytest`).
- Node.js, Go or Rust only if your own domains use them.

## Step 1: copy the repository

Start a new history, so your project does not carry this one's commits.

```bash
git clone --depth 1 https://github.com/matheuscardhosoo/ai-first-monorepo.git my-project
cd my-project
rm -rf .git
git init -b master
```

## Step 2: decide what to keep

The repository has two kinds of content. **Keep the machinery. Replace the examples.**

| Keep (the machinery) | Replace or empty (this project's own content) |
|---|---|
| `Makefile`, `.githooks/`, `.github/workflows/` | `apps/web`, `apps/api-gateway` (example apps, rules only) |
| `.ai/` (skills, templates, scripts, MCP list) | `packages/auth`, `packages/database` (example packages, rules only) |
| `.claude/`, `.cursor/`, `.gemini/` | `docs/epics/*`, `docs/specs/*`, `docs/plans/*` (keep each `README.md`) |
| `packages/common`, `packages/context-router`, `packages/agent-evals` | `docs/backlog/`, `docs/evals/EVAL-*`, `docs/rca/INC-*` |
| `docs/sdlc.md`, `docs/guide/`, `docs/adr/0001-…`, `docs/adr/0002-…` | the lessons under "Anti-Patterns" in `docs/knowledge/lessons-learned.md`, if they do not fit you |

```bash
rm -rf apps/web apps/api-gateway packages/auth packages/database docs/backlog
find docs/epics docs/specs docs/plans docs/evals docs/rca -type f ! -name README.md -delete
```

## Step 3: describe your project

1. **Edit the first paragraph of `AGENTS.md`.** Say what the product is and which languages you use. Keep the hard rules. Keep the file under 5,000 bytes.
2. **Create your domains.** One folder per deployable thing in `apps/`, one per shared piece in `packages/`. Each one gets:
   - a manifest (`package.json`, `pyproject.toml`, `go.mod` or `Cargo.toml`), so `make test` finds it;
   - an `AGENTS.md` of max 2,500 bytes: what the domain does, its public contract, what it may depend on, and its local rules. Copy the style of `packages/context-router/AGENTS.md`.
3. **Edit the guide.** Change the repository name in `docs/_config.yml` and the GitHub links in `docs/index.md`, `docs/guide/` and the root `README.md`. Then remove the lines that point to this project's own history, which step 2 deleted:
   - the "Night mode" section at the end of `docs/guide/lifecycle.md` (it links to EPIC-003);
   - the last sentence of "Lock before you edit" in `docs/guide/how-it-works.md` (it links to SPEC-AIF-12);
   - the "Known gaps" items in `docs/guide/review-checklist.md` (write your own).

   Run `make check-docs`. It lists every remaining broken link with its file and line, so you can fix them until it passes.

## Step 4: teach the search tool your domains

The evals ask the search tool fixed questions with known answers. The current questions are about the example domains, so they fail after step 2.

1. Edit `packages/agent-evals/agent_evals/datasets.py`. Write at least 2 questions per domain, in the words a teammate would use ("add a refund endpoint", not "payments/api.py").
2. Rebuild the index and record the new baseline:

```bash
make index-context
make eval
make eval-accept
```

Commit the new `packages/agent-evals/expected.json` with one sentence that says why the baseline changed.

## Step 5: switch everything on

```bash
make install-hooks     # turn on the pre-commit check
make install-agents    # write the MCP config for Claude Code, Cursor and Gemini
make verify            # every check must pass before your first commit
git add -A && git commit -m "chore: start from the AI-first template"
```

## Step 6: set up GitHub

These are human-only steps. Agents are told never to do them.

1. Create the repository and push `master`.
2. Create the labels. The `ready` label is the most important one:
   ```bash
   gh label create ready --color 0E8A16 --description "Human approved: an agent may start"
   gh label create ai-first --color 5319E7
   gh label create bug --color D73A4A --force
   gh label create size:S --color C2E0C6
   gh label create size:M --color FEF2C0
   gh label create size:L --color F9D0C4
   ```
3. Protect `master`: require a pull request, and require the "Build & Test" check to pass.
4. Choose a merge style (squash or rebase), and tell the agents in `.ai/skills/GITHUB.md` → Repository facts.
5. Optional: publish this guide. Go to Settings → Pages, choose "Deploy from a branch", then `master` and `/docs`.

## Step 7: bring your first idea

Open your agent at the repository root and say, for example:

> Run the product-pipeline skill on this idea: small shops need to send invoices from their phone.

Then follow the road on [Life of a change](lifecycle.md). Your first two decisions are the Product Owner gate and the Architect gate.

## Tips for the first weeks

- **Start small.** Do 2 or 3 trivial issues first, so you see the whole road end to end in 1 hour.
- **Read the run journals.** They show where agents hesitate. That is where your rules are unclear.
- **Grow the rules from real mistakes.** When an agent gets something wrong twice, add a line to the domain's `AGENTS.md` or a lesson, not a long essay.
- **Keep the root `AGENTS.md` small.** Move detail into domain files, skills or `docs/`.
- **Run an audit after a month.** `tech-debt-audit` on your busiest domain shows what drifted.
