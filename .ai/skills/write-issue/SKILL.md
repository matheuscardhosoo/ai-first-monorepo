---
name: write-issue
description: Writes a self-contained, agent-executable GitHub issue — goal, evidence, the only files to read, numbered steps, out-of-scope, and acceptance criteria that are commands with expected output — and creates it with gh. Use to turn a slice, a bug report, a trivial or simple request, or a follow-up into a ticket another (possibly smaller) agent can implement.
---

# Write an agent-executable issue

A good issue lets a small model finish the work with no extra context. (12-Factor Agents, factor 13: pre-fetch the context the agent will need.)

Read `.ai/skills/CONVENTIONS.md` and `.ai/skills/GITHUB.md` first.

## Inputs
One of: a slice row from a spec, a bug report, a trivial/simple request, a follow-up from a PR.

## Checklist
```
- [ ] 1. Find the facts
- [ ] 2. Draft the body
- [ ] 3. Self-check
- [ ] 4. Create the issue
```

## 1. Find the facts (budget: max 10 file reads)
- Locate the code and rules: `make search-context INTENT="..."`; if `.codegraph/` exists, `codegraph explore "<symbols>"`.
- Collect evidence: file paths with line numbers, the failing command and its output, or the behavior ids.
- Decide the tier (CONVENTIONS → Tiers). If it is medium or complex, stop: it needs `product-pipeline` or `tech-design` first.

## 2. Draft the body — use exactly these sections
```markdown
## Goal
<1–2 sentences: what is true when this is done>

## Why
<evidence: paths:lines, command output, behavior ids @B-..., spec/epic links>

## Context to load
<bullet list of the ONLY files the agent reads; line ranges for files > 300 lines>

## Scope
1. <step> — files: <paths> — verify: `<command>`
2. ...

## Out of scope
<what not to touch; tempting extras>

## Acceptance criteria
- [ ] `<command>` → <expected output or exit code>
- [ ] Behavior @B-<epic>-<n> has a test that fails before and passes after.
- [ ] `make verify` (or `make test`) → exit 0

## Suggested model tier
<small | mid | frontier> — <one reason>
```
Rules:
- Every acceptance item is a command plus the expected result. "Works correctly" is not an acceptance item.
- Name files exactly. Do not write "update the relevant files".
- Max 8 scope steps. More means the issue must split.
- Follow the writing rules in CONVENTIONS.

## 3. Self-check
Read the body as a new agent that knows nothing. Answer: can I start without asking a question? Is every acceptance item checkable by a command? If any answer is no, fix the body.

## 4. Create
- Title: `<ID or area>: <imperative summary>` (≤ 80 chars).
- `gh issue create --title "<title>" --body-file <tmp.md> --label ai-first` (add a `size:S|M|L` label).
- Do not add the `ready` label. Only a human adds it.
- Before creating, search for duplicates: `gh issue list --search "<key words> in:title" --state all --json number,title,state`. If one exists, comment there instead.
- If `gh` fails, use the REST fallback in GITHUB.md; if that fails too, save the body to `docs/backlog/<slug>.md` and tell the human.
- Report the issue URL.
