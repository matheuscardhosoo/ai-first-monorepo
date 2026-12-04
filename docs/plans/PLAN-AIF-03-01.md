---
plan_id: "PLAN-AIF-03-01"
issue: "https://github.com/matheuscardhosoo/ai-first-monorepo/issues/3"
epic_id: "AIF-03"
spec_id: "AIF-03"
status: "completed"
agent_id: "claude-sonnet-5-5"
created_at: "2026-12-03T23:59:30Z"
locked_files:
  - path: "CLAUDE.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:59:30Z"
  - path: "GEMINI.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:59:30Z"
  - path: ".cursorrules"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:59:30Z"
  - path: ".cursor/rules/agents.mdc"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:59:30Z"
  - path: "guidelines.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:59:30Z"
  - path: "Makefile"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:59:30Z"
  - path: ".ai/scripts/check-agent-docs.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:59:30Z"
  - path: "packages/common/tests/test_check_agent_docs.py"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:59:30Z"
  - path: "docs/adr/0002-hybrid-context-discovery-routing.md"
    mode: "exclusive"
    acquired_at: "2026-12-03T23:59:30Z"
---

# Execution plan: single source of truth for agent instructions

Branch: `aif-03-single-source-instructions` (from `origin/master` at 380c355).

Human decision (step 4): `web-context` prints `AGENTS.md`, then `.ai/skills/architecture-standards/SKILL.md`.

Files read beyond "Context to load": `check-locks.py`, `base_validator.py`, `agentic_validator.py`, `test_check_boundaries.py` (script and test style).

## 1. Pre-flight
- [x] Issue has the `ready` label.
- [x] `make check-locks` passes.
- [x] `BaseAgenticValidator` signatures verified in `packages/common/agentic_validator.py`.

## 2. Locks
| File | Mode | Why |
|---|---|---|
| `CLAUDE.md` | exclusive | Thin wrapper |
| `GEMINI.md` | exclusive | Thin wrapper |
| `.cursorrules` | exclusive | Delete |
| `.cursor/rules/agents.mdc` | exclusive | New Cursor rule |
| `guidelines.md` | exclusive | Delete |
| `Makefile` | exclusive | check-agent-docs, web-context, verify |
| `.ai/scripts/check-agent-docs.py` | exclusive | New drift check |
| `packages/common/tests/test_check_agent_docs.py` | exclusive | Tests for the check |
| `docs/adr/0002-hybrid-context-discovery-routing.md` | exclusive | Decision item 5 |

## 3. Test list
| Behavior / acceptance item | Test (file :: name) | Mutation-checked |
|---|---|---|
| Wrapper import line and size limit | test_check_agent_docs.py | yes: failed before the script existed |
| Legacy files rejected | test_check_agent_docs.py | same |
| Duplicated `##` heading rejected | test_check_agent_docs.py | same, plus manual paste |
| `web-context`, sizes, `verify` | acceptance commands | N/A |

## 4. Steps
- [x] **Step 1:** Replace `CLAUDE.md` — verify: `wc -c CLAUDE.md`
- [x] **Step 2:** Replace `GEMINI.md` — verify: `wc -c GEMINI.md`
- [x] **Step 3:** Delete `.cursorrules`, add `.cursor/rules/agents.mdc` — verify: `test ! -e .cursorrules`
- [x] **Step 4:** Delete `guidelines.md`, add `web-context` — verify: `make web-context | head -3`
- [x] **Step 5:** Add `check-agent-docs.py` — verify: unit tests
- [x] **Step 6:** Add `check-agent-docs` target to `verify` — verify: `make verify`
- [x] **Step 7:** Edit ADR 0002 item 5 — verify: `git diff docs/adr`

## 5. Rollback
```bash
git checkout -- <locked paths>   # and delete the new files
# then set status: failed (or rolled_back) to release the locks
```

## Run journal
- 2026-12-03T23:59Z · implement-issue · plan · locks taken · next: step 1
- 2026-12-03T23:59Z · implement-issue · steps 1-7, acceptance, self-review · no fix attempts needed; `make verify` exit 0 · next: PR, human review
