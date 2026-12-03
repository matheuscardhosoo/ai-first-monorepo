## Goal
Root `AGENTS.md` — loaded into **every** session and every subagent — drops from ~2,400 tokens to **≤ 1,200 tokens (≤ 5,000 bytes)** without losing any rule, and a check keeps it there. Domain `AGENTS.md` files get a budget too.

## Why (evidence)
- Root `AGENTS.md` is 9,751 bytes (~2,440 tokens). About a third is content an agent does not need on every turn: the 35-line Mermaid SDLC diagram, the duplicated 7-row skills table (also in `.ai/agents/README.md`), the monorepo tree (also in `MAP.md`), and the model-tiering prose (also in `.ai/cost-optimization.md`).
- Model names are stale and will keep going stale: "Claude 3.5 Sonnet / 3.7 Sonnet", "GPT-4", "o1", "GPT-4o-mini". Tier names age better than version names.
- Codegraph treats the root instructions file as a budgeted resource: its `AGENTS.md` opens with a size note, keeps "critical build/test/arch rules" in root and moves long methodology into a nested `docs/AGENTS.md`; its installer comment states the cost argument directly — "The main agent reads it every turn … the duplication-cost argument still bounds its size."
- Note: Codex truncates project docs at `project_doc_max_bytes` (32 KiB default) — not a risk today, but a budget check prevents it forever.

## Context to load
- `AGENTS.md`, `.ai/cost-optimization.md`, `MAP.md` (first 20 lines), `.ai/agents/README.md`

## Scope
1. Create `docs/sdlc.md` and **move** (not copy) into it: the Mermaid diagram, the full skills table with gate conditions, and the detailed lock-engine procedure (AGENTS.md section 4 steps 1–5).
2. Rewrite root `AGENTS.md` to this outline (keep every *rule*; cut prose, tables and diagrams):
   1. *What this repo is* (2 lines).
   2. *Commands* — the `make` targets list (one line each; include `verify`).
   3. *Hard rules* (numbered, one line each): boundary invariants 1–3; English only; strict typing at boundaries; no code without `product_approved` Epic + `tech_approved` Spec (or a GitHub issue labelled `ready`); declare locks + `make check-locks` before editing; max 2 fix attempts then stop; bounded output (`| tail -n 50`); read line ranges for files > 300 lines.
   4. *Where to look* — "Domain rules: `<domain>/AGENTS.md`. Find the right domain: `make search-context INTENT=\"...\"` or `MAP.md`. Full SDLC: `docs/sdlc.md`. Cost rules: `.ai/cost-optimization.md`. Skills: `.ai/skills/`."
   5. *Model tiers* — one line: "frontier tier for skills 01/02/05; small/fast tier for 03/04/07 — see `.ai/cost-optimization.md`."
3. In `.ai/cost-optimization.md`, replace every versioned model name with tier names: **Frontier** (e.g. the current Opus/Gemini Pro/GPT flagship), **Mid** (Sonnet-class), **Small** (Haiku/Flash/mini-class). Add one sentence: "Version names are deliberately omitted; map tiers to current models in your agent's settings."
4. Add `.ai/scripts/check-context-budget.py` (`BaseAgenticValidator` style): violation if root `AGENTS.md` > 5,000 bytes, any `apps/*/AGENTS.md` or `packages/*/AGENTS.md` > 2,500 bytes, or root `AGENTS.md` contains a ```` ```mermaid ```` block. Report bytes and `bytes // 4` estimated tokens per file in `metadata`.
5. Makefile: `check-context-budget` target, added to `verify`. Run `make index-context` afterwards so `INDEX.json`/`MAP.md` reflect the new root.

## Out of scope
- Changing any rule's meaning. Editing domain `AGENTS.md` files (only measure them).

## Acceptance criteria
- [ ] `wc -c AGENTS.md` → ≤ 5,000.
- [ ] Rule coverage: every item in this list is still findable with `grep -n` in AGENTS.md: `packages/ must`, `English`, `product_approved`, `tech_approved`, `check-locks`, `2`, `tail -n`, `search-context`, `docs/sdlc.md`.
- [ ] `grep -c mermaid AGENTS.md` → 0 and `grep -c mermaid docs/sdlc.md` → ≥ 1.
- [ ] `grep -nE "3\.5|3\.7|GPT-4|o1" AGENTS.md .ai/cost-optimization.md` → no matches.
- [ ] `make check-context-budget; echo $?` → 0; `make verify` → 0.
- [ ] `make search-context INTENT="multi-agent file locks" | head -40` still returns the lock rules (from root or `docs/sdlc.md`).

## Suggested model tier
mid (Sonnet-class) — rewriting without losing rules needs care. ~40 minutes.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-04-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-04-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-04: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
