---
name: triage-issues
description: Grooms the GitHub backlog — classifies open issues by tier, size and area, finds duplicates and stale or blocked items, checks each issue against the agent-executable format, asks the author for missing facts, and proposes a ready list and execution order for the human to approve. Use for backlog grooming, sprint or weekly planning, "what should agents work on next", or after a batch of new issues.
---

# Triage issues

Read `.ai/skills/CONVENTIONS.md` and `.ai/skills/GITHUB.md` first. Triage **proposes**. Only a human adds `ready` or closes issues.

## Checklist
```
- [ ] 1. Collect
- [ ] 2. Classify each issue
- [ ] 3. Check executability
- [ ] 4. Find duplicates, stale and blocked
- [ ] 5. Apply safe labels + comment questions
- [ ] 6. Propose the ready list and order
```

## 1. Collect (bounded)
`gh issue list --state open --limit 100 --json number,title,labels,updatedAt,assignees,body --jq '.[] | {n:.number, t:.title, l:[.labels[].name], u:.updatedAt, a:[.assignees[].login], b:(.body[0:600])}'`
Read full bodies only for issues you will act on. Max 30 issues per run; continue next run from the journal note.

## 2. Classify each issue
| Field | Values | How |
|---|---|---|
| Tier | trivial / simple / medium / complex | CONVENTIONS → Tiers |
| Size | `size:S` (< 30 min agent) / `size:M` (30–90) / `size:L` (> 90) | Count scope steps and domains |
| Kind | `bug` / feature / `design` / chore | From the goal |
| Path | `implement-issue` / `write-issue` (rewrite) / `product-pipeline` / `tech-design` | Medium/complex work is not ready for `implement-issue` |

## 3. Executability check (from `write-issue`)
An issue is **agent-ready** only if all are true:
- Has Goal, Why with evidence, Context to load, numbered Scope, Out of scope, Acceptance criteria as commands with expected output.
- Every file it names exists (`git ls-files <path>`), or the issue says it creates it.
- Its dependencies are closed: search "depends on", "after #", "AIF-NN" references, and check their state.
- It is not larger than `size:L`.

## 4. Duplicates, stale, blocked
- **Duplicate:** same goal or same files as another open issue. Search: `gh issue list --search "<key words> in:title,body" --state all --json number,title,state`.
- **Stale:** no update in 30+ days and not `ready`.
- **Blocked:** depends on an open issue, or needs a human decision.

## 5. Safe actions you may take
- Add or correct `size:*`, `bug`, `design` and area labels.
- Comment on an issue that fails the executability check, with the exact missing items as a checklist and one question per gap. One comment per issue per run; do not repeat a question already asked.
Do not: add `ready`, close, assign people, or edit issue bodies. Propose those in the report.

## 6. Report to the human
Write `docs/backlog/TRIAGE-<date>.md` and show a summary:
```markdown
## Proposed ready (in order)
| # | Issue | Tier | Size | Why ready | Depends on |
## Needs rewrite (use write-issue)
## Needs product/tech work first
## Duplicates (proposed close → keep #)
## Stale / blocked
## Questions for you
```
Then ask: "Add `ready` to these issues?" with the list as options.

## Budget
Max 30 issues, 30 API calls and 10 comments per run.
