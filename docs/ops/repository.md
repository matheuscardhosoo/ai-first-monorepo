# Repository facts

The facts of this repository that agents need before any branch, commit, pull request or label change. The shared rules for `gh` and `git push` are in `.ai/skills/GITHUB.md`; this file is the product's own (group `starter` in `.ai/template-sync/files.json`), so edit it when your repository differs.

## Facts
- Default branch: `master`. Merge style: squash (the PR title becomes the commit message).
- Branch name: `<id-lowercase>-<slug>` for issue work (`aif-07-router-hygiene`), `fix/<slug>` or `chore/<slug>` otherwise.
- Commit and PR title: `<ISSUE-ID>: <imperative summary>` (`AIF-NN: Remove duplicated governance from search results`). Without an issue id: `<type>(<scope>): <summary>` with type in `feat | fix | docs | refactor | test | chore | ci`.
- Labels: `ai-first`, `ready` (human only), `bug`, `design`, `evals`, `size:S|M|L`, area labels. See `docs/backlog/create-issues.sh` for the full list and colors.
