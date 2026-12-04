---
plan_id: "PLAN-AIF-21-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/36"
epic_id: "AIF-12"
spec_id: "SPEC-AIF-12"
status: "in_progress" # pending | in_progress | completed | failed | rolled_back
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
- [ ] **Step 1:** `normalize_lock_path()` — verify: `make test-domain DOMAIN=packages/common`
- [ ] **Step 2:** ref encoding and owner record commit
- [ ] **Step 3:** acquire (sorted order, atomic create, rollback, idempotent re-acquire, 4 h lease)
- [ ] **Step 4:** release with `--force-with-lease`
- [ ] **Step 5:** `make lock-acquire PLAN=<id>`, `make lock-release PLAN=<id>`; fail closed on network error or 10 s timeout
- [ ] **Step 6:** `check-locks.py` reads the registry; conflicts are violations; drift is a warning; compared-plan count; no `origin` → 1 warning
- [ ] **Step 7:** `implement-issue` steps 3 and 8 call the targets
- [ ] **Step 8:** tests with a bare `origin` and two temp clones

## 5. Rollback
```bash
git checkout origin/master -- .ai/scripts/check-locks.py Makefile .ai/skills/implement-issue/SKILL.md packages/common/tests/test_check_locks.py
git rm -q .ai/scripts/lock_registry.py .ai/scripts/lock-acquire.py .ai/scripts/lock-release.py packages/common/tests/test_lock_registry.py
# then set status: failed (or rolled_back) to release the locks
```

## Run journal
- 2026-12-04T14:00Z · plan written · branch `aif-21-lock-registry` from `origin/master` in a separate worktree
