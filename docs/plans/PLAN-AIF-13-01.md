---
plan_id: "PLAN-AIF-13-01"
issue: "#13"
epic_id: ""
spec_id: ""
status: "failed"
agent_id: "claude-opus-5-5-fork-aif-13"
created_at: "2026-12-04T19:34:33Z"
last_checkpoint: "2026-12-04T19:39:02Z"
resume_count: 0
fix_attempts: 2
locked_files:
  - path: "docs/plans/PLAN-AIF-13-01.md docs/knowledge/lessons-learned.md CHANGELOG.md AGENTS.md packages/context-router/AGENTS.md .ai/scripts/check-knowledge.py packages/common/tests/test_check_knowledge.py Makefile .ai/skills/debug-rca/SKILL.md INDEX.json MAP.md"
    mode: "exclusive"
    acquired_at: "2026-12-04T19:34:33Z"
---

# Execution plan: AIF-13 knowledge loop with evidence

## 1. Pre-flight
- [x] Issue #13 has the `ready` label.
- [x] Batch run on `aif-ready-batch` (single PR for the ready queue); no own branch or PR.

## 2. Scope
- [x] 1. Entry format in `lessons-learned.md`; convert the 3 existing rules.
- [x] 2. Entries R-005… from merged AIF PRs (AIF-02, -03, -04, -09, -11, -21).
- [x] 3. Root `CHANGELOG.md` (`## [Unreleased]`) and the CHANGELOG hard rule in `AGENTS.md`.
- [x] 4. Status anchoring rule in `AGENTS.md`.
- [ ] 5. Do-not-regress block in `packages/context-router/AGENTS.md` (≤ 2,500 bytes).
- [x] 6. `.ai/scripts/check-knowledge.py` + `make check-knowledge` in `verify`.
- [x] 7. `.ai/skills/debug-rca/SKILL.md` lesson step uses the format and the check.

## 3. Test list
- 4 bullet keys required → `test_check_knowledge.py::test_missing_enforced_by_fails_naming_entry`
- Unique ids → `test_duplicate_id_fails`; sequential ids → `test_gap_in_ids_fails`
- CHANGELOG `## [Unreleased]` → `test_missing_unreleased_fails`, `test_missing_changelog_fails`
- Clean files pass → `test_valid_files_pass`
- Docs items: `grep -c "^### R-"`, `grep -m1 '^## \[' CHANGELOG.md`, `make check-context-budget`.

## Run journal
- 2026-12-04T19:39:02Z · AIF-13 · steps 1–4, 6, 7 done (commits bf55bce, d2c3e97); `make verify` passes.
- 2026-12-04T19:39:02Z · AIF-13 · step 5 FAILED (circuit breaker, 2 attempts). Adding any "Do not regress" block to `packages/context-router/AGENTS.md` makes `make eval-gate` fail: INTENT-017 ("How do we prove a change did not make agents find the wrong docs?") drops from rank 1 (`packages/agent-evals`) to rank 2 (`packages/context-router` becomes top-1).
  - Hypothesis: the block's metric vocabulary (top-1/top-3, no-match, payload, intents, regress) is close to INTENT-017 in the hybrid index, so context-router outranks agent-evals.
  - Attempt 1: dropped the `eval-gate`/golden bullet → still FAIL (same INTENT-017 message).
  - Attempt 2: 4-line block without "accuracy"/"eval" words → still FAIL (same message).
  - Removing the block → PASS. The file was rolled back; the golden file was NOT changed (R-007).
  - Human decision needed: (a) accept the new ranking with `make eval-accept` and a PR note, (b) put the numbers in `packages/agent-evals/AGENTS.md` instead, or (c) keep them only in `docs/evals/`.
  - Measured numbers for the block (`make eval`, 2026-12-04, this branch): top-1 72.4%, top-3 86.2%, no-match 100%, average router payload 764 tokens, mean latency 10.6 ms (EVAL-2026-12-04; 34.5 ms on a loaded machine in this run).
