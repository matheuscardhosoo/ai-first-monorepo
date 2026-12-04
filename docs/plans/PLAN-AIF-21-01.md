---
plan_id: "PLAN-AIF-21-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/36"
epic_id: "AIF-12"
spec_id: "SPEC-AIF-12"
status: "completed" # pending | in_progress | completed | failed | rolled_back
agent_id: "claude-opus-implement-issue"
created_at: "2026-12-04T14:00:00Z"
locked_files:
  - path: ".ai/scripts/lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T14:00:00Z"
  - path: ".ai/scripts/lock-acquire.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T14:00:00Z"
  - path: ".ai/scripts/lock-release.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T14:00:00Z"
  - path: ".ai/scripts/check-locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T14:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-04T14:00:00Z"
  - path: ".ai/skills/implement-issue/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T14:00:00Z"
  - path: "packages/common/tests/test_lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T14:00:00Z"
  - path: "packages/common/tests/test_check_locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-04T14:00:00Z"
  - path: "docs/plans/PLAN-AIF-21-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T14:00:00Z"
---

# Execution plan: remote-ref lock registry (AIF-21, spec slice S1)

## 1. Pre-flight
- [x] Issue #36 has the `ready` label. Spec SPEC-AIF-12 is `tech_approved`.
- [x] `make check-locks` passes.
- [x] Dependencies: stdlib only (Python 3.9 target). Git commands verified against git 2.55: `commit-tree`, `mktree`, `push --force-with-lease=<ref>:<expect>` (empty expect = ref must not exist), `ls-remote`, `fetch`, `cat-file`, `check-ref-format`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/lock_registry.py` | exclusive | New: normalization, ref encoding, acquire, release, read |
| `.ai/scripts/lock-acquire.py`, `.ai/scripts/lock-release.py` | exclusive | New: thin CLIs for the make targets |
| `.ai/scripts/check-locks.py` | exclusive | Read the registry; normalize plan paths |
| `Makefile` | exclusive | `lock-acquire`, `lock-release` targets |
| `.ai/skills/implement-issue/SKILL.md` | exclusive | Steps 3, 5 and 8 call the new targets (`.claude/skills` is a symlink to `.ai/skills`) |
| `packages/common/tests/test_lock_registry.py`, `packages/common/tests/test_check_locks.py` | exclusive | Tests |

## 3. Test list
| Acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Clone B acquire on A's path → non-zero, names plan A | `test_lock_registry.py :: CliTest.test_second_clone_is_refused_and_names_holder` | yes |
| Two concurrent acquires → exactly 1 wins | `test_lock_registry.py :: RegistryTest.test_concurrent_acquires_one_wins` | yes |
| Spellings `./`, `//`, `y/../`, case → refused | `test_lock_registry.py :: RegistryTest.test_other_spellings_are_refused` | yes |
| Re-acquire with 1 extra path → old kept, only new printed | `test_lock_registry.py :: CliTest.test_reacquire_adds_only_new_path` | yes |
| 3 paths, 2nd held → no ref of this plan remains | `test_lock_registry.py :: RegistryTest.test_partial_failure_rolls_back` | yes |
| Unreachable origin → acquire non-zero | `test_lock_registry.py :: CliTest.test_unreachable_origin_fails_closed` | yes |
| No origin → check-locks exit 0 + 1 warning | `test_check_locks.py :: RegistryCheckTest.test_no_origin_warns_once` | yes |
| Registry conflict in check-locks keeps the violation format | `test_check_locks.py :: RegistryCheckTest.test_registry_conflict_is_violation` | yes |
| Normalization rules (reject absolute, `../`, `.git/`, root) | `test_lock_registry.py :: NormalizeTest.*` | yes |
| Skill text calls `lock-acquire` | `git grep -n "lock-acquire" .claude/skills/implement-issue/SKILL.md` | n/a |

## 4. Steps
- [x] **Step 1:** `normalize_lock_path()` — verify: `make test-domain DOMAIN=packages/common`
- [x] **Step 2:** ref encoding and owner record commit
- [x] **Step 3:** acquire (sorted order, atomic create, rollback, idempotent re-acquire, 4 h lease)
- [x] **Step 4:** release with `--force-with-lease`
- [x] **Step 5:** `make lock-acquire PLAN=<id>`, `make lock-release PLAN=<id>`; fail closed on network error or 10 s timeout
- [x] **Step 6:** `check-locks.py` reads the registry; conflicts are violations; drift is a warning; compared-plan count; no `origin` → 1 warning
- [x] **Step 7:** `implement-issue` steps 3 and 8 call the targets
- [x] **Step 8:** tests with a bare `origin` and two temp clones

## 5. Rollback
```bash
git checkout origin/master -- .ai/scripts/check-locks.py Makefile .ai/skills/implement-issue/SKILL.md packages/common/tests/test_check_locks.py
git rm -q .ai/scripts/lock_registry.py .ai/scripts/lock-acquire.py .ai/scripts/lock-release.py packages/common/tests/test_lock_registry.py
# then set status: failed (or rolled_back) to release the locks
```

## Run journal
- 2026-12-04T14:00Z · plan written · branch `aif-21-lock-registry` from `origin/master` in a separate worktree
- 2026-12-04T14:20Z · red · 2 test files committed; collection failed on the missing module (expected)
- 2026-12-04T14:40Z · green · 35 tests pass. Mutations checked: no case-folding (1 fail), no `--atomic` (1 fail, after adding `test_race_lost_mid_push_leaves_no_ref`; the snapshot check alone hid it), no re-read after a rejected push (1 fail)
- 2026-12-04T14:45Z · design note · one `git push --atomic` per plan with a `--force-with-lease` per ref replaces "create one by one, release on failure": the server applies all refs or none, so no rollback push is needed
- 2026-12-04T14:50Z · live check · `make lock-acquire PLAN=PLAN-AIF-21-01` against GitHub created 9 refs in 3.5 s; `make check-locks` → PASS, registry ok, 0 warnings
- 2026-12-04T14:50Z · acceptance note · the issue's `git grep -n "lock-acquire" .claude/skills/...` cannot match: `.claude/skills` is a symlink and git does not follow it. Proof uses `grep` through the symlink and `git grep` on `.ai/skills/implement-issue/SKILL.md`
- 2026-12-04T14:55Z · completed · `make verify` passes; registry locks are released with `make lock-release` once the PR is open
- 2026-12-04T16:10Z · review fixes · reopened for the six PR 42 review findings (forked code review, user approved all six). Registry locks taken again with `make lock-acquire`
- 2026-12-04T16:20Z · red · 11 new or changed tests fail on the old code: `.git` segment, read writes no local ref, push timeout applied / not applied, release timeout, server rejection (API and CLI), CLI unreachable message, check-locks offline warning, ref-name lookup, malformed record. The parallel-reads test passed on the old code (timing), so the no-local-ref test pins finding 2
- 2026-12-04T16:35Z · green · fix attempt 1 of 2 for the offline warning: git's multi-line stderr made 5 warning lines; warnings are now one line each. 108 tests pass in `packages/common`
- 2026-12-04T16:40Z · live check · a fresh empty repo read the GitHub registry (9 locks, fetch by object id) and wrote no ref
- 2026-12-04T16:45Z · completed · `make verify` passes; registry locks are released with `make lock-release` after the push
