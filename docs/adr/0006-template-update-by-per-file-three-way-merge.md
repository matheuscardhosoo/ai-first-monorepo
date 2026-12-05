# ADR 0006: Template updates by a per-file three-way merge of release tags

## Status
Accepted (2026-12-05, Matheus, with SPEC-004 tech approval). Source: `docs/specs/SPEC-004-template-onboarding-and-sync.md` sections 2.3–2.4 and 3, slices S5–S6.

## Context
A product repository created with the template button has no shared git history with the template. It must take template releases into shared files and keep its own changes in them (EPIC-004 B-004-14, B-004-16, B-004-17). A human must review every update as 1 pull request (B-004-18, B-004-20). The epic allowed a 2-hour spike to choose the engine.

## Options considered
- **A. `git merge --allow-unrelated-histories` of the release tag, then drop non-shared paths.** The first merge conflicts on every file, and the product history fills with template commits.
- **B. `copier update` (external generator).** Rejected with Shape B by the Product Owner: template restructure, new dependencies, no proposal.
- **C. Own diff and merge code.** Rebuilds `git merge-file`.
- **D. Fetch release tags into `refs/template/*`, then a three-way merge per shared file with `git merge-file`: base = template at the recorded release, theirs = template at the target release, ours = product HEAD — selected.**

## Decision
1. `make template-update` fetches `refs/tags/v*` from the template repository in `project.json` into `refs/template/*`. It never pushes these refs.
2. The target is the highest semver tag above the recorded version. A published GitHub release is the only source of tags, so unreleased work is never proposed.
3. Before the merge, base and target content pass through the identity rewrite that onboarding used. The base pair uses the template identity in `project.json` at the recorded tag; the target pair uses the one at the target tag. Onboarding's own edits then never show as local changes, and a template rename does not leak.
4. The decision table for each shared path of the target map is fixed in SPEC-004 section 2.3 (`plan_file`, 12 ordered rows). Conflicts keep the local content or get `git merge-file` markers. A file the owner deleted stays deleted (`kept_deleted`). The tool never resolves a conflict.
5. The tool commits to branch `template/update` with the trailer `Template-Update: <version>`, pushes with `--force-with-lease`, and edits the open pull request or creates 1. It never merges and never enables auto-merge. If the branch holds a commit without the trailer (a human fix), it stops and changes nothing.
6. Spike evidence (git 2.55.0): on the B-004-14 input, `git merge-file -p` keeps the local "Max 3" and adds the new step (exit 0). On the B-004-16 input, it writes markers on the limit line (exit 1).

## Consequences
- Positive: no new dependency; git's tested merge; the product history gets 1 commit per update; the rules are a pure function with a table test.
- Negative: no rename detection (delete + add). A conflict in a Python or JSON file makes the proposal CI red until a human resolves it. The update needs network access to the template repository and `gh` for the pull request.
- Follow-ups: revisit a scheduled update and a per-file opt-out list after 3 adopters (EPIC-004 no-gos).
