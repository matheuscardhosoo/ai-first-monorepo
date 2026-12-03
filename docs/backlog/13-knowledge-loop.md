## Goal
Every lesson in `docs/knowledge/lessons-learned.md` states *when* it was learned, *what evidence* produced it and *what check enforces it*, and a `CHANGELOG.md` gives agents a cheap way to know what is released vs in progress.

## Why (evidence)
- `docs/knowledge/lessons-learned.md` has 3 generic anti-patterns and an empty "Resolved Incident Summaries" section. Generic rules ("use dependency injection") don't change agent behavior; rules tied to a concrete incident and an automated check do.
- Codegraph's house rules (root `AGENTS.md` → "House rules") show the pattern that works on agents:
  - Each rule carries its incident: e.g. "#3501 … was answered 'patched in 1.6.5' from that release's notes, and the bundle took 36 seconds on 1.6.5" → rule: *before saying a report is fixed, run what it reports.*
  - "Anchor [reports] to a date and version before drawing conclusions" — using `grep -m1 '^## \[' CHANGELOG.md` for the last release and `git log --first-parent main -1` for the last commit.
  - "Do not regress" sections in the domain guide that hold the measured target (e.g. "a flow question resolves in 1 call on small repos … Read/Grep = 0") so a reviewer can check a PR against a number, not a feeling.

## Context to load
- `docs/knowledge/lessons-learned.md`, `.ai/templates/04-bug-rca.md`
- `.ai/skills/maintenance-rca/SKILL.md` (or `.ai/skills/06-maintenance-observability.md` before AIF-05)
- `packages/context-router/AGENTS.md`
- The merged PRs of AIF-02 … AIF-11 (`gh pr list --state merged --search "AIF-" --limit 20`) — they are the evidence for the first real entries.

## Scope
1. **Entry format** — rewrite `lessons-learned.md` header to define it, and convert the 3 existing rules:
   ~~~markdown
   ### R-001 — Gates must fail loudly
   - Learned: 2026-12-03 (AIF-02)
   - Evidence: Makefile targets ended in `|| true`; broken code passed `make test`.
   - Rule: Never append `|| true` or `2>/dev/null` to a verification command.
   - Enforced by: `make verify` (`grep -n "|| true" Makefile` must only hit `clean`).
   ~~~
   An entry with no "Enforced by" says `Enforced by: review only` — making the gap visible.
2. Add entries R-002… for each merged AIF PR that taught something (at least: gates (AIF-02), duplicated instructions (AIF-03), constant metrics (AIF-09), never-installed hook (AIF-11)).
3. **CHANGELOG.md** at the root, Keep-a-Changelog format, with `## [Unreleased]` listing the merged AIF items in one line each, and a rule in AGENTS.md "Hard rules": "Every PR adds one line under `## [Unreleased]` in CHANGELOG.md."
4. **Status anchoring rule** — one line in AGENTS.md: "Before saying something is fixed, re-run the exact reproduction; check `grep -m1 '^## \[' CHANGELOG.md` and `git log -1` to tell released vs merged vs in progress."
5. **Do-not-regress block** in `packages/context-router/AGENTS.md` (≤ 8 lines) with the measured numbers from the latest `make eval` (AIF-09): top-1, top-3, no-match accuracy, average payload tokens, p50 latency — and "a PR that lowers any of these must say why".
6. **Check** `.ai/scripts/check-knowledge.py` (`BaseAgenticValidator` style): every `### R-` entry has the 4 bullet keys; IDs are unique and sequential; CHANGELOG has an `## [Unreleased]` section. Add to `verify`.
7. Update the RCA skill (step that appends to lessons-learned) to use the new format.

## Out of scope
- Release automation or version bumps.

## Acceptance criteria
- [ ] `grep -c "^### R-" docs/knowledge/lessons-learned.md` → ≥ 7.
- [ ] `make check-knowledge; echo $?` → 0; delete an "Enforced by" line → exit 1 naming the entry; revert.
- [ ] `grep -m1 '^## \[' CHANGELOG.md` → `## [Unreleased]`.
- [ ] `packages/context-router/AGENTS.md` contains the do-not-regress block and stays ≤ 2,500 bytes (`make check-context-budget`).
- [ ] `make verify` → 0.

## Suggested model tier
small (Haiku/Flash-class). ~30 minutes.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-13-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-13-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-13: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
