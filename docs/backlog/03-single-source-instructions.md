## Goal
`AGENTS.md` is the only file with project guidance. Every tool-specific file (`CLAUDE.md`, `GEMINI.md`, Cursor rules) is a tiny wrapper that imports or points to it, and a check fails CI if they drift apart again.

## Why (evidence)
- `CLAUDE.md` is a **byte-identical copy** of `AGENTS.md` (9,861 bytes each, `cmp` reports no difference). ADR 0002 says it was "merged … and symlinked", but it is a copy — the next edit to one will silently not reach the other.
- `guidelines.md` has already drifted: it lists `make tree` and lacks `index-context`, `search-context`, `eval`, `eval-gate`, `verify`.
- `.cursorrules` is Cursor's legacy single-file format; current Cursor reads `.cursor/rules/*.mdc`.
- Codegraph's pattern: `CLAUDE.md` is 735 bytes — `@AGENTS.md` plus 3 Claude-only notes, and the explicit rule "edit AGENTS.md, not this wrapper" (`CLAUDE.md` in colbymchenry/codegraph). Claude Code expands `@path` imports in `CLAUDE.md`; Gemini CLI expands `@./path` imports in `GEMINI.md`.

## Context to load
- `AGENTS.md`, `CLAUDE.md` (first 10 lines only — it is a copy), `GEMINI.md`, `.cursorrules`, `guidelines.md`
- `docs/adr/0002-hybrid-context-discovery-routing.md` (section "Decision", item 5)
- `Makefile` (target list only)

## Scope
1. Replace `CLAUDE.md` with exactly:
   ~~~markdown
   # CLAUDE.md

   Canonical guidance lives in AGENTS.md — imported below. Edit AGENTS.md, never this file.

   @AGENTS.md

   ## Claude-only notes
   - Skills are auto-discovered from `.claude/skills/` (see AGENTS.md → Skills).
   - Domain rules: Claude Code loads nested `AGENTS.md` only when imported; use `make search-context INTENT="..."` or `@packages/<domain>/AGENTS.md` to pull one in.
   ~~~
2. Replace `GEMINI.md` with the same shape: title, one sentence, `@./AGENTS.md`, and a "Gemini-only notes" list containing only what is truly Gemini-specific today (model routing line). Nothing duplicated from AGENTS.md.
3. Delete `.cursorrules`; create `.cursor/rules/agents.mdc`:
   ~~~markdown
   ---
   description: Project rules — canonical source is AGENTS.md
   alwaysApply: true
   ---
   Read and follow `AGENTS.md` at the repo root before any change. Domain rules: the `AGENTS.md` inside the domain folder you are editing.
   ~~~
4. `guidelines.md` (paste-into-web-chat bundle): delete it and add Makefile target `web-context` (`## Print a paste-ready bundle for web chats`) that prints `AGENTS.md` followed by `.ai/skills/00-architecture-standards.md` (or its new location after AIF-05, whichever exists) to stdout. The bundle is generated, so it can't drift.
5. Add `.ai/scripts/check-agent-docs.py` using `BaseAgenticValidator` (same style as `check-locks.py`). Violations:
   - `CLAUDE.md` missing the line `@AGENTS.md`, or larger than 1,500 bytes.
   - `GEMINI.md` missing `@./AGENTS.md`, or larger than 1,500 bytes.
   - `.cursorrules` or `guidelines.md` exists.
   - Any `##` heading of `AGENTS.md` that also appears verbatim in `CLAUDE.md` or `GEMINI.md` (duplication).
6. Makefile: add `check-agent-docs` target and add it to `verify` (from AIF-02).
7. ADR 0002, Decision item 5: change "symlinked" to "imported via thin wrapper files (`@AGENTS.md`), enforced by `make check-agent-docs`".

## Out of scope
- Shrinking `AGENTS.md` itself (AIF-04). Moving skills (AIF-05).

## Acceptance criteria
- [ ] `wc -c CLAUDE.md GEMINI.md` → each under 1,500 bytes.
- [ ] `make check-agent-docs; echo $?` → JSON with 0 violations, `0`.
- [ ] Temporarily paste the first `##` section of AGENTS.md into CLAUDE.md → `make check-agent-docs` exits 1 naming the duplicated heading. Revert.
- [ ] `make web-context | head -3` starts with the AGENTS.md title; `test ! -e guidelines.md && test ! -e .cursorrules`.
- [ ] `make verify` still exits 0.

## Suggested model tier
small (Haiku/Flash-class). ~20 minutes.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-03-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-03-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-03: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
