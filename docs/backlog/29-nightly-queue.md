## Goal
`make nightly-queue` prints the nightly work queue as JSON: each `ready` issue with its state, order and base branch. The rules move from the scheduled-task prompt into a tested script.

## Why
- Spec: `docs/specs/SPEC-003-nightly-implement-review-loop.md` (slice S3). Behaviors @B-003-11 and @B-003-12.
- On 2026-12-04 the nightly run built a 5-level stack (#27 ← #28 ← #29 ← #30 ← #31). The main shared files are the generated `INDEX.json` and `MAP.md`.
- The state rules (NEW / STALLED / LIVE / DONE / FAILED, max 3 resumes, 30-minute live window) exist only in the scheduled-task prompt.

## Context to load
- `.ai/scripts/check-locks.py` (how plan frontmatter is read)
- `.ai/templates/03-execution-plan.md`
- `.ai/skills/GITHUB.md` (section "If `gh` cannot reach GitHub": REST only)
- `packages/common/tests/test_check_locks.py` (test pattern)

## Scope
1. Write tests first in `packages/common/tests/test_nightly_queue.py`. Inject the GitHub and git reads as functions, so tests use fixtures and no network. Cover: each state; `resume_count: 3` → needs-human; a `## Review rounds` section with an open round → loop open, ordered before NEW (@B-003-12); dependency order ("depends on #n", "after #n", AIF-NN); 2 issues that share only `INDEX.json`/`MAP.md` → both base `master` (@B-003-11); a real shared file → stacked; max stack depth 2; cap 6 issues. — verify: tests fail.
2. Write `.ai/scripts/nightly-queue.py`. Real reads: `gh api repos/{owner}/{repo}/issues?state=open&labels=ready`, `gh api .../pulls?state=open`, `git ls-remote --heads origin`, `git show origin/<branch>:docs/plans/PLAN-<ID>-01.md`. Generated files are a constant list. Output: JSON list of `{issue, id, state, branch, base, order, reason}`. — verify: `make test-domain DOMAIN=packages/common`
3. Add `nightly-queue` to the `Makefile` (not a dependency of `verify`: it needs the network). — verify: `make nightly-queue | python3 -m json.tool | head -20`

## Out of scope
- The `nightly-run` skill and the scheduled-task change (slice S5).
- Rebasing or retargeting existing PRs.

## Acceptance criteria
- [ ] `make nightly-queue` on the real repo → valid JSON; each entry has a `state` and a `reason`
- [ ] Behaviors @B-003-11 and @B-003-12 each have a test that fails before and passes after.
- [ ] `make verify` → exit 0

## Suggested model tier
mid — git and GitHub reads behind injected functions; never below Sonnet.
