---
plan_id: "PLAN-AIF-01-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/1"
epic_id: "AIF-01"
spec_id: "AIF-01"
status: "completed" # pending | in_progress | completed | failed | rolled_back
agent_id: "claude-opus-5-5"
created_at: "2026-12-03T22:00:00Z"
locked_files:
  - path: ".github/ISSUE_TEMPLATE/agent-task.yml"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:00:00Z"
  - path: ".github/ISSUE_TEMPLATE/config.yml"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:00:00Z"
  - path: "docs/plans/PLAN-AIF-01-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T22:00:00Z"
---

# Execution plan: Agent task issue form

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] Dependencies and signatures I will use are verified in the code or manifest. (N/A — YAML config only; field set taken from `.ai/skills/write-issue/SKILL.md` §2.)

Scope change, confirmed by the human in this session (answers to the 2026-12-03 triage questions):
- Cut scope to the two issue-form files. Scope steps 3–4 already shipped in PR #15.
- Make the form fields match the sections in `write-issue` §2.
- Acceptance item 4 becomes: `git diff --stat origin/master` lists only the 2 form files and this plan.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.github/ISSUE_TEMPLATE/agent-task.yml` | exclusive | New issue form (scope step 1) |
| `.github/ISSUE_TEMPLATE/config.yml` | exclusive | Issue chooser config (scope step 2) |
| `docs/plans/PLAN-AIF-01-01.md` | exclusive | This plan |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Form exists and is valid YAML | `test -f .github/ISSUE_TEMPLATE/agent-task.yml && python3 -c "import yaml;yaml.safe_load(open('.github/ISSUE_TEMPLATE/agent-task.yml'))"` → exit 0 | Yes — fails before the file exists |
| Form fields match `write-issue` §2 sections | `python3` check: textarea labels == the 6 `##` sections in write-issue §2, plus a `tier` dropdown | Yes — fails before the file exists |
| config.yml valid with `blank_issues_enabled: true` | `python3 -c "import yaml;assert yaml.safe_load(open('.github/ISSUE_TEMPLATE/config.yml'))['blank_issues_enabled'] is True"` → exit 0 | Yes — fails before the file exists |
| No other files changed | `git diff --stat origin/master` → only the 3 locked files | N/A — diff check |

## 4. Steps
- [x] **Step 1:** Create `.github/ISSUE_TEMPLATE/agent-task.yml` with write-issue fields — verify: YAML load + field check
- [x] **Step 2:** Create `.github/ISSUE_TEMPLATE/config.yml` with `blank_issues_enabled: true` — verify: YAML load + assert

## 5. Rollback
```bash
git checkout -- .github/ISSUE_TEMPLATE docs/plans/PLAN-AIF-01-01.md
# then set status: failed (or rolled_back) to release the locks
```

## Run journal
- 2026-12-03T22:00Z · implement-issue · plan · Locks acquired; scope cut to 2 form files per human answers · next: step 1
- 2026-12-03T22:15Z · implement-issue · steps 1–2 · Form + config created; field check green, mutant (renamed label) killed · next: PR
- 2026-12-03T22:20Z · implement-issue · verify · AC1 exit 0; AC2/AC3 already on master (PR #15); diff = 3 locked files. `make test`: 5 pre-existing collection errors in packages/context-router (ModuleNotFoundError: context_router), unrelated · next: human review of PR
