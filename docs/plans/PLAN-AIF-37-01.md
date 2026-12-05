---
plan_id: "PLAN-AIF-37-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/65"
epic_id: "EPIC-004"
spec_id: "SPEC-004"
status: "completed" # pending | in_progress | completed | failed | rolled_back
agent_id: "claude-opus-worker-aif-37"
created_at: "2026-12-05T18:00:00Z"
last_checkpoint: "2026-12-05T19:00:00Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/template-sync/files.json"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: ".ai/template-sync/project.json"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: ".ai/scripts/template_sync.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: ".ai/scripts/check-template.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: ".ai/scripts/release-check.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: "packages/common/tests/test_template_map.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: "packages/common/tests/test_release_check.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: ".ai/skills/GITHUB.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: "docs/ops/repository.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: ".ai/skills/release/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: "docs/guide/reference.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: "CHANGELOG.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
  - path: "docs/plans/PLAN-AIF-37-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T18:00:00Z"
---

# Execution plan: AIF-37 template file map, check-template, release-check

## 1. Pre-flight
- [x] Issue #65 has the `ready` label; EPIC-004 `product_approved`, SPEC-004 `tech_approved`.
- [x] `make check-locks` passes.
- [x] `gh run list --commit` and `--json name,status,conclusion,headSha` exist in gh 2.106.0.

Worktree note: this session already runs in its own worktree (`.claude/worktrees/trusting-gates-7749a9`), so the branch was created there with `git checkout -b aif-37-template-file-map origin/master` instead of `make agent-start` (which would create a second worktree). Locks taken with `make lock-acquire`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/template-sync/files.json`, `project.json` | exclusive | New data files (scope 1, 2) |
| `.ai/scripts/template_sync.py`, `check-template.py`, `release-check.py` | exclusive | New scripts (scope 3, 4, 6) |
| `packages/common/tests/test_template_map.py`, `test_release_check.py` | exclusive | New tests |
| `Makefile` | exclusive | `check-template` in `verify`, `release-check`, `-include Makefile.local` |
| `.ai/skills/GITHUB.md`, `docs/ops/repository.md` | exclusive | Repository facts split (scope 5) |
| `.ai/skills/release/SKILL.md` | exclusive | Scope 7 |
| `docs/guide/reference.md`, `CHANGELOG.md` | exclusive | Scope 8 |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| @B-004-1 unmapped file is reported | `test_template_map.py :: CheckPathsTest.test_unmapped_path_is_reported` | yes: red before the module; mutation first-match-wins → 2 fail |
| @B-004-1 tie between groups is an error | `test_template_map.py :: CheckPathsTest.test_tie_between_groups_is_reported` | yes |
| @B-004-1 longest entry wins | `test_template_map.py :: ResolveTest.test_longest_entry_wins` | yes |
| map validation (schema, groups, prefix form) | `test_template_map.py :: ParseFileMapTest.*` | yes |
| repo map covers every tracked file | `test_template_map.py :: RepositoryMapTest.test_every_tracked_file_has_one_group` | yes |
| @B-004-2 failing / running / missing run, red check-template refuse | `test_release_check.py :: ReleaseReadinessTest.*` | yes: mutations ignoring conclusion (2 fail) and status (1 fail) |
| `make check-template` exit 0 / exit 1 naming new file | acceptance commands in PR body | — |
| repository facts moved | `grep -n "Repository facts" docs/ops/repository.md` | — |

## 4. Steps
- [x] **Step 1:** `files.json` covering every `git ls-files` path — verify: `make check-template`
- [x] **Step 2:** `project.json` with template identity, `version: "v0.0.0"`, `template: null`
- [x] **Step 3:** `template_sync.py` pure core (map load/validate, resolve, unmapped and ties) — verify: `python3 -m pytest packages/common/tests/test_template_map.py -q`
- [x] **Step 4:** `check-template.py` + `check-template` in `verify` (SKIP when `template` set)
- [x] **Step 5:** Repository facts → `docs/ops/repository.md`, pointer in `GITHUB.md`; `-include Makefile.local`
- [x] **Step 6:** `release-check.py` + target (not in verify); pure decision in `template_sync.py` — verify: `python3 -m pytest packages/common/tests/test_release_check.py -q`
- [x] **Step 7:** release skill: step 1 `make release-check`; step 4 bumps `project.json` version; `### Needs manual change`
- [x] **Step 8:** reference.md names both targets; CHANGELOG line

## 5. Rollback
```bash
git checkout -- <locked paths>
# then set status: failed (or rolled_back) to release the locks
```

## Checkpoint
- Last finished step: Step 8
- Next step: PR
- Open failure and hypothesis:
- Open questions (posted on the issue):

## Review rounds
| Round | MRS | Verdict | Findings (id: status) |
|---|---|---|---|

## Run journal
- 2026-12-05T18:00Z · implement-issue · plan · branch `aif-37-template-file-map`, plan and locks written · next: tests for the pure core
- 2026-12-05T18:20Z · implement-issue · step 3 · tests red (module missing), then green: 27 passed · next: map
- 2026-12-05T18:35Z · implement-issue · step 1 · first map used `.ai/` as a shared prefix, so a new `.ai/scripts/x.py` passed. Shared files are now exact entries (ADR 0005: every new template file needs 1 map line); only example and history folders are prefixes · next: docs
- 2026-12-05T18:45Z · implement-issue · step 5 · `## Repository facts` stays in GITHUB.md as the 1-line pointer, so `git-workflow` and `new-project.md` references still resolve without touching them · next: verify
- 2026-12-05T19:00Z · implement-issue · verify · 1 type-check failure in the new test helpers (Optional spec), fixed; `make verify` exit 0; `make release-check` PASS on 6f772e9 · next: PR
