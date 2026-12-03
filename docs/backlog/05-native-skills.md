## Goal
The 8 SDLC skills become Agent Skills (`<name>/SKILL.md` with `name` + `description` frontmatter) that Claude Code discovers automatically and loads only when relevant, and the 7 personas become subagent definitions whose frontmatter **pins the model tier** — turning the cost-tiering policy from a suggestion into configuration.

## Why (evidence)
- `.ai/skills/0X-*.md` have no frontmatter, so no agent discovers them; an agent only finds them if it reads `AGENTS.md` and then opens the file — or never. Native skills use progressive disclosure: only the one-line `description` sits in context until the skill is needed, then the body loads.
- `.ai/agents/*.md` personas describe model tiers in prose (`.ai/cost-optimization.md` → Lever 2) but nothing enforces them. Claude Code subagent files (`.claude/agents/<name>.md`) accept `model:` and `tools:` in frontmatter, so "execution runs on the small tier" becomes a setting.
- Codegraph's skills (`.claude/skills/agent-eval/SKILL.md`, `.claude/skills/add-lang/SKILL.md`) follow this format: a `description` that says **when** to use it ("Use when the user runs /agent-eval or asks to test, benchmark, audit…"), a copy-able checklist, numbered steps with exact commands, and a final "report" step.

## Context to load
- All files in `.ai/skills/` and `.ai/agents/`
- `AGENTS.md` (section that lists skills), `.ai/cost-optimization.md` (Lever 2 table)

## Scope
1. For each file, create the folder + `SKILL.md`, move the body (`git mv` then edit), and add frontmatter:

   | Old file | New path | `name` |
   |---|---|---|
   | `00-architecture-standards.md` | `.ai/skills/architecture-standards/SKILL.md` | `architecture-standards` |
   | `01-business-discovery.md` | `.ai/skills/business-discovery/SKILL.md` | `business-discovery` |
   | `02-technical-design.md` | `.ai/skills/technical-design/SKILL.md` | `technical-design` |
   | `03-development-execution.md` | `.ai/skills/development-execution/SKILL.md` | `development-execution` |
   | `04-test-validation.md` | `.ai/skills/test-validation/SKILL.md` | `test-validation` |
   | `05-code-review-governance.md` | `.ai/skills/code-review-governance/SKILL.md` | `code-review-governance` |
   | `06-maintenance-observability.md` | `.ai/skills/maintenance-rca/SKILL.md` | `maintenance-rca` |
   | `07-continuous-evaluator.md` | `.ai/skills/continuous-evaluator/SKILL.md` | `continuous-evaluator` |

   Frontmatter format (description ≤ 300 chars, must say WHEN to use it, third person):
   ~~~yaml
   ---
   name: business-discovery
   description: Socratic product discovery that turns a feature request into docs/epics/EPIC-<id>.md with zero technical details. Use when a new feature, problem or initiative is raised and no approved Epic exists yet.
   ---
   ~~~
   Then, in each body, add near the top a "Checklist" code block that lists the skill's steps as `- [ ]` items (derived from the existing sections; do not invent new steps). Keep the original numbering of phases in the body text (e.g. "Skill 03") so existing docs still read correctly.
2. Create the symlink `.claude/skills -> ../.ai/skills` (`ln -s ../.ai/skills .claude/skills`). `.ai/skills/` stays the canonical location for all tools.
3. Convert each persona in `.ai/agents/` into `.claude/agents/<name>.md` (move, then delete `.ai/agents/` except a `README.md` that points to `.claude/agents/`). Frontmatter:
   ~~~yaml
   ---
   name: senior-engineer
   description: Implements an approved spec or a `ready` GitHub issue with TDD, file locks and the 2-attempt circuit breaker. Use for code execution tasks.
   model: haiku        # tier from .ai/cost-optimization.md: opus=frontier, sonnet=mid, haiku=small
   ---
   ~~~
   Tier mapping (from the cost playbook): product-manager, staff-architect, gatekeeper → `opus`; senior-engineer, qa-engineer, evaluator → `haiku`; sre-healer → `sonnet`. Body: the persona text plus one line "Load skill `<skill-name>` first."
4. Update every reference to old paths: run `grep -rn "\.ai/skills/0\|\.ai/agents/" --include=*.md --include=*.json --include=*.py --include=Makefile .` and fix each hit (AGENTS.md, `.ai/cost-optimization.md`, templates, `GEMINI.md`, `Makefile` `web-context` target if AIF-03 landed). Re-run `make index-context`.
5. Add a check to `.ai/scripts/check-agent-docs.py` (from AIF-03; create a minimal one if absent): every `.ai/skills/*/SKILL.md` has frontmatter with `name` equal to its folder name and a non-empty `description` ≤ 1,024 chars; every `.claude/agents/*.md` has `name`, `description`, `model`.

## Out of scope
- Rewriting skill content beyond the frontmatter + checklist. The `implement-issue` skill (AIF-01) already uses the new format — just make sure it lives at `.ai/skills/implement-issue/`.

## Acceptance criteria
- [ ] `ls .ai/skills/*/SKILL.md | wc -l` → 9 (8 converted + implement-issue).
- [ ] `ls .ai/skills/*.md 2>/dev/null | wc -l` → 0.
- [ ] `readlink .claude/skills` → `../.ai/skills`.
- [ ] `grep -L "^model:" .claude/agents/*.md` → no output.
- [ ] `grep -rn "\.ai/skills/0" . --include=*.md --include=*.py --include=*.json --include=Makefile` → no output.
- [ ] `make verify` → exit 0.
- [ ] Manual smoke test (human): start Claude Code in the repo, type `/` — `business-discovery` and the other skills appear in the list.

## Suggested model tier
small (Haiku/Flash-class) — mostly mechanical. ~30 minutes.

---

### How to execute this issue (for the implementing agent)

1. If `.ai/skills/implement-issue/SKILL.md` exists, **load it and follow it** — it is the canonical protocol. Otherwise (it is created by **AIF-01**), follow this minimal protocol:
   - Branch: `git switch -c aif-05-<short-slug>` from an up-to-date `master`.
   - This issue **is** the approved Epic + Spec (label `ready` = human approval). Do not write `docs/epics/` or `docs/specs/` files for it.
   - Create `docs/plans/PLAN-AIF-05-01.md` from `.ai/templates/03-execution-plan.md`, list every file you will touch under `locked_files`, set `status: in_progress`, run `make check-locks`.
   - Do the steps in order. After each step, run the step's verification command and paste only the **last 30 lines** of output into your reasoning (`cmd 2>&1 | tail -n 30`).
   - Anti-flailing: max **2** fix attempts on the same failure; then stop, set plan `status: failed`, and comment on the issue with what you tried and the exact error.
   - When every acceptance criterion passes: set plan `status: completed`, commit (`AIF-05: <summary>`), push, open a PR whose body has `Closes #<this issue number>` and a checklist of the acceptance criteria with the command output that proves each one.
2. Read **only** the files listed under "Context to load". Do not crawl the repo.
3. Do not expand scope. Anything you notice outside "Scope" goes into a PR comment titled "Follow-ups", not into code.
