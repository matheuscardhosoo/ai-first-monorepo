---
title: Use it for a new project
nav_order: 4
---

# Use it for a new project

This page takes you from the template to your first approved idea. Plan about 20 minutes.

## What you need

- `git`, `make` and Python 3.9 or newer.
- The GitHub CLI (`gh`), signed in with `gh auth login`.
- A coding agent that reads `AGENTS.md` (Claude Code, Cursor, Gemini CLI, Codex and others).
- For the full gate locally: `ruff`, `mypy` and `pytest` (`python3 -m pip install ruff mypy pytest`).
- Node.js, Go or Rust only if your own domains use them.

## Step 1: create your repository from the template

On the template's GitHub page, click **Use this template**, then **Create a new repository**. Clone your new repository.

## Step 2: run `make onboard`

Run it once, at the root of your clean clone. Give it 4 values: the product name, the code-host owner, a 1-line description and the issue prefix.

```bash
make onboard NAME=invoice-hub OWNER=acme DESCRIPTION="Invoices for small shops." PREFIX=INV PREVIEW=1
make onboard NAME=invoice-hub OWNER=acme DESCRIPTION="Invoices for small shops." PREFIX=INV
```

The first command prints the plan and changes nothing. The second one applies it:

1. It deletes the example domains and the template's history (epics, specs, plans, evals, RCAs, ADRs, backlog). Each history folder keeps its `README.md`.
2. It writes your identity into the shared and starter files: links, the site config, and examples such as `INV-NN`. Links pinned to a template release (`/blob/v<version>/`) stay.
3. It resets `CHANGELOG.md` (it records the template version you started from) and the product eval questions.
4. It records your identity and the template version in `.ai/template-sync/project.json`.
5. It runs `make index-context`, `make eval-accept` and `make verify`, and stops on the first failure.

On a terminal, it asks for a missing value. Without a terminal, a missing value stops it. A second run changes nothing. To undo a run before you commit, run `git restore . && git clean -fd`.

Then commit the result and switch on the local tools:

```bash
git add -A && git commit -m "chore: onboard from the template"
make install-hooks     # turn on the pre-commit check
make install-agents    # write the MCP config for Claude Code, Cursor and Gemini
```

## Step 3: do the host steps

`make onboard` ends with these steps. They are human-only: agents are told never to do them.

1. Push `master`.
2. Create the labels. `ready` is the most important one: a human adds it, then an agent may start. `make onboard` prints the `gh label create` commands.
3. Turn on branch protection for `master`: require a pull request and the "Build & Test" check.
4. Choose a merge style (squash or rebase), and write it in `docs/ops/repository.md`.
5. Optional: publish this guide. Go to Settings → Pages, choose "Deploy from a branch", then `master` and `/docs`.

## Step 4: bring your first idea

Open your agent at the repository root and say, for example:

> Run the product-pipeline skill on this idea: small shops need to send invoices from their phone.

Then follow the road on [Life of a change](lifecycle.md). Your first two decisions are the Product Owner gate and the Architect gate.

When you add a domain, give it a manifest, an `AGENTS.md` of max 2,500 bytes, and at least 2 eval questions in `packages/agent-evals/datasets-product.json`. Then run `make index-context` and `make eval-accept`.

## Take template releases

When the template publishes a release, bring its shared files into your repository with 1 pull request:

```bash
make template-update DRY_RUN=1   # print the plan, change nothing
make template-update             # push branch template/update and open or refresh its pull request
```

It merges each shared file three ways (your copy, the template at your recorded release, the new release) and never touches your starter files. Read the pull request top-down:

1. **Conflicts.** Resolve each one on the `template/update` branch. Your file is kept, or it holds `<<<<<<< local` markers.
2. **Needs manual change.** Apply each line by hand, for example in `AGENTS.md`, or reject it. The tool never runs these lines.
3. **Kept deleted.** Files you deleted stay deleted.

Then merge the pull request yourself. A new release refreshes the same pull request. If you pushed your own fix to the branch, merge or close the pull request first.

**A repository created before `make onboard` existed** has no recorded release. Record it once by hand: in `.ai/template-sync/project.json`, set `"template": {"repository": "<template owner>/<template name>", "version": "<the release your copy started from>"}`. If the file does not exist, copy it from that template release first and write your own `identity`. Commit it, then run `make template-update DRY_RUN=1`.

## Tips for the first weeks

- **Start small.** Do 2 or 3 trivial issues first, so you see the whole road end to end in 1 hour.
- **Read the run journals.** They show where agents hesitate. That is where your rules are unclear.
- **Grow the rules from real mistakes.** When an agent gets something wrong twice, add a line to the domain's `AGENTS.md` or a lesson.
- **Keep the root `AGENTS.md` small.** Move detail into domain files, skills or `docs/`.
- **Run an audit after a month.** `tech-debt-audit` on your busiest domain shows what drifted.
