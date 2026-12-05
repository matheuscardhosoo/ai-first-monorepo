# Changelog

All notable changes to this repo are listed here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Every PR adds one line under `## [Unreleased]`. No version has been released yet.

## [Unreleased]

### Added
- AIF-42: `make template-update` commits the plan to `template/update` and opens or refreshes 1 pull request with the release notes; `check-pr-body --branch template/update` accepts `Template release: v<version>`.
- AIF-41: `make template-update DRY_RUN=1` finds the latest template release and prints a per-file three-way merge plan for shared files: local changes kept, conflicts listed first.
- AIF-40: `make onboard` writes the product identity into shared and starter files, splits eval questions into shared and product files, and ends with `make index-context`, `make eval-accept` and a green `make verify`.
- AIF-39: `make onboard` deletes the example domains and template history after a preview, and refuses a dirty tree, missing answers and a second run (#67).
- AIF-38 (part 2): `make check-template` fails when a shared or kept starter file cites a template history id or holds the issue prefix in another form than `<PREFIX>-NN`; docs and packages cite none (#66).
- AIF-38 (part 1): Shared `.ai/` scripts, skills, hooks and Makefile cite no template history id, and `nightly-queue.py` reads the issue prefix from `project.json` (#66).
- AIF-37: Template file map `.ai/template-sync/files.json`, project identity, `make check-template` (in `verify`), `make release-check`, and repository facts moved to `docs/ops/repository.md` (#65).
- EPIC-004: SPEC-004 (template onboarding and updates), ADR 0005 and 0006, and slice issues AIF-37 to AIF-42 (#65–#70).
- AIF-01: Agent-task issue form and the `implement-issue` skill (#16).
- AIF-03: `AGENTS.md` is the single source of agent instructions (#24).
- AIF-05: Personas as native Claude Code subagents with a pinned model tier (#29).
- AIF-06: Per-agent MCP configs generated from `.ai/mcp/servers.json` (#28).
- AIF-09: Honest retrieval evals: 33-intent dataset and golden regression gate (#31).
- AIF-11: Working git pre-commit hook and soft Claude Code hooks (#30).
- AIF-12: Spec for parallel agents with worktrees and a cross-branch lock registry (#26, #35).
- AIF-21: Remote-ref lock registry read by `make check-locks` (#42, #47).
- AIF-07: Leaner context-router responses: no duplicated governance, 2 default MCP tools, success-shaped misses.
- AIF-08: Opt-in CodeGraph code-intelligence layer and `make code-index`, `affected`, `test-affected`, `cycles`.
- AIF-10: Real-agent A/B harness (`make eval-agents`, spend-gated).
- AIF-13: Dated lessons with evidence and enforcement, this changelog, and `make check-knowledge`.
- AIF-22: Lock lease, heartbeat, `make locks` and `make unlock`.
- AIF-23: `make agent-start` and `make agent-finish` (one worktree per plan).
- AIF-24: Directory locks, domain warnings and contract-file conflicts.
- AIF-25: Lock checks at edit time, in pre-commit and in CI (`check-locks-diff`).
- AIF-26: `make lock-adopt` for in-progress plans.
- AIF-27: One PR body template and `make check-pr-body`.
- AIF-28: Review finding schema, `make review-score` and ADR 0003.
- AIF-29: `make nightly-queue`.
- AIF-30: `review-loop` skill and `make review-loop-next`.
- AIF-31: `nightly-run` skill and the scheduled-task instruction in `docs/ops/nightly.md`.
- AIF-32: `make review-calibration`.
- AIF-33: `make check-index` gate for a stale `INDEX.json` and `MAP.md` (#56).
- EPIC-004: Epic for template onboarding and template updates in product repositories.

### Changed
- AIF-02: Quality gates fail on error; `make verify` runs every gate (#17).
- AIF-04: Root `AGENTS.md` slimmed under a byte budget (#27).

### Fixed
- AIF-18: `make verify` runs the `packages/common` tests (#21).
- AIF-19: The boundary check ignores path strings in `packages/common` (#23).
- AIF-20: context-router tests run against a fixture repo (#22).
- AIF-34: `make index-context`, the index sync, the watcher and `make check-index` share one rule that skips `AGENTS.md` files in nested checkouts and `.claude/worktrees/` (#58).
- AIF-35: Rebuilding the index leaves `INDEX.json` and `MAP.md` untouched when only `generated_at` would change, so `make verify` keeps the tree clean (#60).
- AIF-36: `make agent-finish` cleans up a plan whose merged branch GitHub deleted on origin, and pushes no plan status to it.
- README: the GitHub Pages guide link works again (Pages enabled from `master:/docs`); adds a "Working with the agents" flowchart and tips.
