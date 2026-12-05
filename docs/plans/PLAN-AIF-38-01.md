---
plan_id: "PLAN-AIF-38-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/66"
epic_id: "EPIC-004"
spec_id: "SPEC-004"
status: "completed" # pending | in_progress | completed | failed | rolled_back
agent_id: "claude-opus-worker-aif-38"
created_at: "2026-12-05T20:00:00Z"
last_checkpoint: "2026-12-05T20:00:00Z"
resume_count: 0
fix_attempts: 0
locked_files:
  - path: ".ai/scripts/template_sync.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/check-template.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/template-sync/files.json"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_template_history.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/agent-finish.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/agent-start.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/check-locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/check-pr-body.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/lock-acquire.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/lock-adopt.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/lock-release.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/nightly-queue.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/release-check.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/review-calibration.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/review-loop-next.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/review-score.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/scripts/unlock.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/skills/nightly-run/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/skills/release/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/skills/review-loop/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/skills/review-pr/SKILL.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".ai/templates/05-tech-debt-eval.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".claude/hooks/before-edit.sh"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".githooks/pre-commit"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: ".github/ISSUE_TEMPLATE/agent-task.yml"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/backlog/README.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/code-intelligence.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/evals/README.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/guide/how-it-works.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/guide/lifecycle.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/guide/new-project.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/guide/reference.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/guide/review-checklist.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/knowledge/lessons-learned.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/ops/nightly.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/ops/repository.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/agent-evals/README.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/agent-evals/agent_evals/ab_eval.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/agent-evals/agent_evals/gatekeeper.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/agent-evals/agent_evals/stream_parse.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/agent-evals/scripts/ab_run.sh"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/agent-evals/tests/test_agent_ab.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_agent_worktree.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_check_knowledge.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_check_locks.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_code_intelligence.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_lock_registry.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_nightly_ops_doc.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_nightly_queue.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_pre_commit_hook.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_release_check.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_review_calibration.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_review_loop_next.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_review_score.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/common/tests/test_template_map.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "packages/context-router/tests/test_resilience.py"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "CHANGELOG.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
  - path: "docs/plans/PLAN-AIF-38-01.md"
    mode: "exclusive"
    acquired_at: "2026-12-05T20:00:00Z"
---

# Execution plan: AIF-38 no template history ids in shared files

## 1. Pre-flight
- [x] Issue #66 has the `ready` label; EPIC-004 `product_approved`, SPEC-004 `tech_approved`.
- [x] `make check-locks` passes.
- [x] Signatures verified: `template_sync.resolve_path`, `BaseAgenticValidator.add_violation(file, message, fix, line)`, `--root`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `.ai/scripts/template_sync.py`, `.ai/scripts/check-template.py` | exclusive | history-id set, prefix forms, scan (scope 1, 2) |
| `.ai/template-sync/files.json` | exclusive | map the new test file as shared |
| `packages/common/tests/test_template_history.py` | exclusive | @B-004-3 tests |
| every other listed file | exclusive | a citation `make check-template` reports (scope 3) |
| `.ai/scripts/nightly-queue.py`, its tests, `test_agent_worktree.py` | exclusive | the issue key regex held the literal template prefix (`AIF-\d+`), a form the onboarding rewrite cannot reach; it now reads `identity.issue_prefix` from project.json (same result in the template) |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| history ids come from history file names, with a digit | test_template_history.py :: HistoryIdsTest | yes |
| `<PREFIX>-<digits>` is a history id; `<PREFIX>-NN` is not | test_template_history.py :: FindCitationsTest | yes |
| other prefix forms are reported | test_template_history.py :: FindCitationsTest::test_other_prefix_form | yes |
| @B-004-3 a shared script citing a spec id fails the full check, names file, line, id | test_template_history.py :: CheckTemplateHistoryTest | yes |
| starter in reset_on_onboard and history files are not scanned | test_template_history.py :: CheckTemplateHistoryTest | yes |
| AC `make check-template` exit 0 | command | — |
| AC append `SPEC-<PREFIX>-12` to release SKILL.md → exit 1 | command | — |

## 4. Steps
- [x] **Step 1:** history id set + citation finder in `template_sync.py` — verify: `python3 -m pytest packages/common/tests/test_template_history.py -q`
- [x] **Step 2:** scan shared and kept starter files in `check-template.py` — verify: same
- [x] **Step 3:** fix every reported line — verify: `make check-template`
- [x] **Step 4:** guide links to template ADRs pinned to a release tag (Q-T1 (a))
- [x] **Step 5:** 1 CHANGELOG line

## 5. Rollback
```bash
git checkout origin/master -- <locked paths>
```

## Run journal
- 2026-12-05T20:00:00Z · implement-issue · plan · branch aif-38-history-ids from origin/master in this worktree (no second worktree). · next: tests
- 2026-12-05T21:30Z · implement-issue · steps 1–5 · test_template_history.py red (11 failed) then green; `make check-template` listed 177 citations in 58 files, all fixed; `make verify` exit 0. Step 4: the guide links to no template ADR, so no link needed pinning. · next: PR
- 2026-12-05T21:45Z · implement-issue · split · diff ~680 lines (> 300), so 2 PRs. Part 1 (`.ai/` + root citations, nightly-queue prefix) goes first because the check cannot be green while docs/ and packages/ still cite ids; part 2 (check, test, docs/, packages/) stacks on it. · next: human review
