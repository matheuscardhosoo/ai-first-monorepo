---
name: tech-design
description: Turns a product_approved epic into a technical spec — design doc with goals, non-goals, alternatives and failure modes, ADRs for significant decisions, and thin vertical slices that each map to locked behaviors — then stops at the architect gate. Use when an epic is approved and needs architecture, a design doc, an ADR, or a breakdown into implementable slices.
---

# Technical design (approved epic → spec + slices)

Sources: Malte Ubl, "Design Docs at Google" (2020); Michael Nygard, "Documenting Architecture Decisions" (2011); Alistair Cockburn, "Elephant Carpaccio"; Bill Wake, INVEST (2003). Same order as spec-driven tools (GitHub Spec Kit, AWS Kiro): requirements → design → tasks.

Read `.ai/skills/CONVENTIONS.md` and `.ai/skills/architecture-standards/SKILL.md` first.

## Pre-flight
1. The epic has `status: product_approved` and `behaviors_locked: true`. If not, stop and name the open gate.
2. Read the epic sections 2 (Shape) and 3 (Behaviors). Do not re-open product decisions. If a behavior is technically impossible inside the appetite, stop and ask the human (a product decision, not yours).
3. For each domain in the shape, load its rules: `make search-context INTENT="<domain need>"`, then that domain's `AGENTS.md`. If CodeGraph is set up (`.codegraph/` exists), use `codegraph explore "<symbols>"` to read the code you will change. Read nothing else.

## Checklist
```
- [ ] 1. Context, goals, non-goals
- [ ] 2. Design
- [ ] 3. Alternatives considered
- [ ] 4. Failure modes + security
- [ ] 5. ADRs
- [ ] 6. Vertical slices
- [ ] 7. Review panel (mode: tech)
- [ ] 8. Architect gate
- [ ] 9. Issues (after approval)
```

## Steps — write `docs/specs/SPEC-<epic-id>-<slug>.md` from `.ai/templates/02-system-design-spec.md`
1. **Context, goals, non-goals.** Goals = the locked behaviors (by id). Non-goals = the epic no-gos plus technical non-goals.
2. **Design.** Placement (`packages/` vs `apps/`) with a reason. Public contracts as typed code blocks. One sequence diagram for the main flow. Data ownership. Trace every component to ≥ 1 behavior id; delete any component without one.
3. **Alternatives considered.** Min 2, each with why it lost. "Do nothing" counts if it is real.
4. **Failure modes + security.** Table: failure → impact → detection → mitigation. Threats: authn/authz, input validation, secrets, data exposure. If the feature uses an LLM: prompt injection (OWASP LLM01) and the lethal trifecta (private data + untrusted input + exfiltration path) — state which leg you remove.
5. **ADRs.** For each decision that is costly to reverse (new dependency, data model, contract, cross-domain boundary), write `docs/adr/NNNN-<slug>.md` (Nygard format: Status `Proposed`, Context, Decision, Consequences). Link them from the spec.
6. **Vertical slices.** Cut the work into thin end-to-end slices (Elephant Carpaccio): each slice delivers ≥ 1 behavior through all layers it needs, and can ship alone. Check each slice against INVEST (Independent, Negotiable, Valuable, Estimable, Small, Testable). Target: each slice = 1 agent session (≤ ~300 changed lines). Table: slice id, behaviors covered, domains touched, files likely touched, depends on, tier.
7. **Review.** Load `review-panel` with `mode: tech`. Resolve findings.
8. **Gate.** Set `status: tech_grilling`. Give the human the gate checklist (every behavior covered by a slice; every slice INVEST; ADRs `Proposed`; blockers resolved). Stop. Only a human sets `tech_approved`.
9. **Issues.** After `tech_approved`: for each slice, load `write-issue` and create one issue. Set ADRs to `Accepted`. Add the issue links to the slice table. Journal entry.

## Budget
Max 1 spec per epic (split the epic if one spec is not enough). Max 12 slices. Max 2 question rounds with the human.
