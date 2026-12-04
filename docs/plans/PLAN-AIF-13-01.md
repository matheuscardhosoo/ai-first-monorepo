---
plan_id: "PLAN-AIF-13-01"
issue: "#13"
epic_id: ""
spec_id: ""
status: "in_progress"
agent_id: "claude-opus-5-5-fork-aif-13"
created_at: "2026-12-04T19:34:33Z"
last_checkpoint: "2026-12-04T19:34:33Z"
resume_count: 0
fix_attempts: 0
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
- [ ] 1. Entry format in `lessons-learned.md`; convert the 3 existing rules.
- [ ] 2. Entries R-005… from merged AIF PRs (AIF-02, -03, -04, -09, -11, -21).
- [ ] 3. Root `CHANGELOG.md` (`## [Unreleased]`) and the CHANGELOG hard rule in `AGENTS.md`.
- [ ] 4. Status anchoring rule in `AGENTS.md`.
- [ ] 5. Do-not-regress block in `packages/context-router/AGENTS.md` (≤ 2,500 bytes).
- [ ] 6. `.ai/scripts/check-knowledge.py` + `make check-knowledge` in `verify`.
- [ ] 7. `.ai/skills/debug-rca/SKILL.md` lesson step uses the format and the check.

## 3. Test list
- 4 bullet keys required → `test_check_knowledge.py::test_missing_enforced_by_fails_naming_entry`
- Unique ids → `test_duplicate_id_fails`; sequential ids → `test_gap_in_ids_fails`
- CHANGELOG `## [Unreleased]` → `test_missing_unreleased_fails`, `test_missing_changelog_fails`
- Clean files pass → `test_valid_files_pass`
- Docs items: `grep -c "^### R-"`, `grep -m1 '^## \[' CHANGELOG.md`, `make check-context-budget`.

## Run journal
