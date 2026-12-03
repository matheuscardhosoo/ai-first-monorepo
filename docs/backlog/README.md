# AIF roadmap backlog (source for GitHub issues)

Self-contained issue bodies for the AI-first hardening roadmap (review of this repo against colbymchenry/codegraph, 2026-12-03).

- `00-tracking.md` — the roadmap index (execution order, dependencies, how to hand an issue to an agent).
- `01…13-*.md` — one issue each; every body ends with the execution protocol an agent must follow.
- `issues.tsv` — file → title → labels.
- `create-issues.sh` — creates labels + all issues with `gh`, then fills real issue numbers into the roadmap table. Safe to re-run (skips titles that already exist).

```bash
gh auth status            # must be logged in
bash docs/backlog/create-issues.sh
```

Issues are created **without** the `ready` label on purpose: `ready` is your approval gate (it plays the role of `product_approved` + `tech_approved`). Add it per issue after review. Once the issues exist, this folder can be deleted — GitHub becomes the source of truth.
