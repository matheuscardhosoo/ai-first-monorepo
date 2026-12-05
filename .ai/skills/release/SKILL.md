---
name: release
description: Prepares a release — collects merged PRs since the last tag, groups them into changelog entries, proposes the next semantic version, updates CHANGELOG.md through a PR, and creates a draft GitHub release for a human to publish. Use when asked to cut, prepare or draft a release, write release notes, bump the version, or summarize what shipped.
---

# Release (draft only)

Read `.ai/skills/CONVENTIONS.md` and `.ai/skills/GITHUB.md` first. The agent drafts. A human publishes the release and pushes tags.

## Checklist
```
- [ ] 1. Find the range
- [ ] 2. Collect merged PRs
- [ ] 3. Propose the version
- [ ] 4. Changelog PR
- [ ] 5. Draft release
```

## 1. Range
- Last tag: `git fetch --tags && git describe --tags --abbrev=0 2>/dev/null || echo "none"`.
- If there is no tag: the range starts at the first commit, and the proposed version is `v0.1.0` (ask the human).
- Run `make release-check 2>&1 | tail -n 40`. It passes only when every workflow run of the `origin/master` HEAD commit ended `success` (a missing or running run fails) and `make check-template` passes. On failure: stop and report its `reasons`. Do not draft a release from a red, running or unchecked `master`.

## 2. Collect
`gh pr list --state merged --base master --search "merged:>=<last-tag-date>" --limit 100 --json number,title,labels,mergedAt`
(Last tag date: `git log -1 --format=%cs <tag>`.)
Group by label or title prefix:
- **Breaking** — any PR whose body says "BREAKING" or that changes a public contract (check its spec/ADR).
- **Added** — `feat`, new capability.
- **Changed** — behavior change, refactor with user impact.
- **Fixed** — `bug`, `fix`.
- **Internal** — `chore`, `ci`, `docs`, `test`, evals (keep short).
Each line: `<imperative summary> (#<pr>)`. Rewrite unclear titles in plain words (CONVENTIONS → Writing rules). Do not invent changes that are not in a PR.

## 3. Version (SemVer)
- Breaking → major (before `v1.0.0`: minor).
- Added → minor. Only Fixed/Changed/Internal → patch.
Ask the human to confirm the version (options: proposed / other).

## 4. Changelog PR
1. Load `git-workflow`; branch `chore/release-<version>`.
2. In `CHANGELOG.md` (Keep a Changelog format): move the `## [Unreleased]` items under `## [<version>] - <YYYY-MM-DD>`, merge in the collected lines, and leave an empty `## [Unreleased]`. Create the file if it does not exist.
3. Set `version` in `.ai/template-sync/project.json` to `<version>` in the same PR (the template's latest release; products read it at each tag). If a package manifest holds the version (`pyproject.toml`, `package.json`), bump it too.
4. If a shared change needs a product to edit a file it owns (a `starter` file in `.ai/template-sync/files.json`, such as `AGENTS.md`), add a `### Needs manual change` subsection to the version's section: 1 line per change, `` `<path>`: <what to change, in plain words> ``. Product updates list these lines in the proposal and never execute them (SPEC-004 2.3, "Release notes contract").
5. Open the PR with `pr-lifecycle`. Title: `chore(release): <version>`.

## 5. Draft release (after the changelog PR is merged)
`gh release create <version> --draft --target master --title "<version>" --notes-file <tmp.md>`
The notes are the changelog section for this version. Report the draft URL. Stop: the human reviews and publishes (publishing creates the tag).

## Budget
Max 100 PRs per release. If more, ask the human to split the range.
