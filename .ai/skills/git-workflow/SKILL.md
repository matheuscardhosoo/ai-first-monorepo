---
name: git-workflow
description: Safe local git for agents — start a branch from fresh master, make small focused commits with the repo's message format, sync with master by rebase, resolve conflicts without losing others' work, and push with force-with-lease only on your own branch. Use when creating a branch, committing, rebasing, updating a branch, resolving merge conflicts, undoing a local mistake, or pushing.
---

# Git workflow

Read `.ai/skills/CONVENTIONS.md` and `.ai/skills/GITHUB.md` first.

## Start
1. `git status --short` must be empty. If not: stop and ask the human what to do with the changes. Do not stash or discard work you did not create.
2. `git switch master && git pull --ff-only`.
3. `git switch -c <branch>` (naming: GITHUB.md → Repository facts).

## Commit
- One logical change per commit: a test, then the code that passes it, then a refactor. Each commit must leave the tests green, except a deliberate red test commit inside the same PR.
- Stage by path: `git add <paths>`. Do not use `git add -A` or `git add .` — they pick up scratch files and secrets.
- Before each commit: `git diff --cached --stat`. Every path must be in your plan's `locked_files`.
- `INDEX.json` and `MAP.md` are generated. When you stage an `AGENTS.md`, run `make index-context` and stage both files. They do not need to be in `locked_files`.
- Message: `<ISSUE-ID>: <imperative summary ≤ 72 chars>`, blank line, then 1–3 lines of why if it is not obvious.
- Never commit: `.env*`, keys, tokens, `.ai/cache/`, `.codegraph/`, build output, large binaries.

## Sync with master
Sync before you open a PR, and when the PR shows conflicts.
```bash
git fetch origin master
git rebase origin/master
```
On conflicts:
1. `git status --short | grep '^UU\|^AA\|^DU\|^UD'` — list the conflicted files.
2. For each file: keep **both** intents. Read the master side as someone else's finished work. Do not delete it to make your change fit.
3. If you cannot tell what the other side meant, stop: `git rebase --abort`, and ask the human. Do not guess.
4. `git add <file>` then `git rebase --continue`. After the rebase, run the domain tests again.

## Push
- First push: `git push -u origin <branch>`.
- After a rebase: `git push --force-with-lease origin <branch>` — only on a branch you created in this task. Never on `master`. Never plain `--force`.
- If push is rejected as non-fast-forward on your own branch, someone else pushed to it: stop and ask.

## Undo (local only, before push)
| Situation | Command |
|---|---|
| Unstage a file | `git restore --staged <path>` |
| Discard your change in one file | `git restore <path>` (only files you changed in this task) |
| Fix the last commit message | `git commit --amend` (only before push) |
| Undo the last commit, keep changes | `git reset --soft HEAD~1` (only before push) |
| Abandon the attempt (circuit breaker) | `git stash push -m "<id> failed attempt"` — keep it; the human decides |

After push, do not rewrite shared history. Add a new commit instead.

## Budget
Max 2 rebase attempts per PR update. If conflicts come back, stop and ask.
