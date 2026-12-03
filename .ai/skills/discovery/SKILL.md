---
name: discovery
description: Writes the discovery brief of an epic — problem, evidence, users, cost of doing nothing, opportunities, success metrics and assumptions — with zero technical detail, plus an optional Working Backwards press release and FAQ. Use as stage 1 of product-pipeline, or when asked to investigate, frame or validate a problem before solutions.
---

# Discovery brief

Problem before solution (Cagan, *Inspired*). Opportunities before options (Torres, *Continuous Discovery Habits*). Write the document before you build (Bryar & Carr, *Working Backwards*).

Read `.ai/skills/CONVENTIONS.md` first. Input: the epic file created by `product-pipeline` (or create one from `.ai/templates/01-epic-intent.md`).

## Anti-contamination rule
Write no technical detail: no frameworks, databases, protocols, services or file paths. If the human proposes a solution, write it under "Candidate solutions (parked)" and ask: "What problem does this solve for the user?"

## Checklist
```
- [ ] 1. Problem statement
- [ ] 2. Evidence
- [ ] 3. Users and current journey
- [ ] 4. Outcome and metrics
- [ ] 5. Opportunities
- [ ] 6. Assumptions and risks
- [ ] 7. PR/FAQ (complex tier only)
- [ ] 8. Probe plan (complex tier only)
```

## Steps — fill section "1. Brief" of the epic
1. **Problem statement.** One paragraph: who has the problem, when, and what it costs them. Then answer: "What happens if we do nothing for 6 months?"
2. **Evidence.** List the facts that show the problem is real: reports, tickets, data, quotes. Label each item `fact` or `belief`. If all items are `belief`, say so in bold.
3. **Users and current journey.** Primary user. Current steps they take today, with the friction at each step.
4. **Outcome and metrics.** One outcome sentence ("Users can … without …"). 1–3 measurable metrics with a baseline and a target. If no baseline exists, write `baseline: unknown — measure first`.
5. **Opportunities.** List 3–5 user needs or pains under the outcome (an opportunity tree with one level). Mark the one this epic targets. Do not list solutions here.
6. **Assumptions and risks.** List the assumptions that, if false, kill the epic. For each: how to check it, and how cheap the check is.
7. **PR/FAQ (complex only).** A 6–10 sentence press release dated at launch, written for the user. Then 5 FAQ items: 3 from users, 2 from the business (cost, risk).
8. **Probe plan (complex only).** The biggest unknown, and the smallest experiment that answers it (interview, prototype, data query). Time-box it.

## Decision questions for the human
Ask these after the draft (CONVENTIONS → Invariant 2):
- "Is this the right problem and user?" (Yes / Narrow it / Different problem)
- "Which opportunity do we target?" (list the top 2–3 + recommend one)
- "Is the evidence enough to continue, or do we run the probe first?" (complex tier only)

## Done when
Every step has content or `N/A — <reason>`. The human answered the decision questions. Journal entry appended.

## Budget
Max 3 question rounds. Max 1 page for the brief (≈ 600 words, excluding the PR/FAQ).
