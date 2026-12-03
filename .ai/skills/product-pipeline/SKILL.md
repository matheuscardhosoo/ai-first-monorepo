---
name: product-pipeline
description: Runs the full product definition for a new idea or problem — intake and tiering, discovery brief, shaping with appetite and options, Gherkin behaviors, adversarial review — and stops at the Product Owner gate. Use when someone brings a feature idea, a problem, a request for a new capability, or asks to "define", "discover", "shape" or "spec out" something.
---

# Product pipeline (idea → approved Epic)

Orchestrates the product stages in order. Each stage is its own skill. This skill decides which stages run, keeps the journal, and stops at each human gate. It never writes technical design.

Read `.ai/skills/CONVENTIONS.md` first.

## Checklist
```
- [ ] 0. Intake + tier
- [ ] 1. Discovery brief        (skill: discovery)
- [ ] 2. Shape + appetite       (skill: shape)
- [ ] 3. Behaviors (Gherkin)    (skill: behaviors)
- [ ] 4. Adversarial review     (skill: review-panel, mode: product)
- [ ] 5. PO gate                (human)
- [ ] 6. Hand-off               (skill: tech-design, new session)
```

## 0. Intake + tier
1. Restate the request in 1–2 sentences. Write the problem, not a solution.
2. Find the next epic id: `ls docs/epics/ | grep -o 'EPIC-[0-9]*' | sort -V | tail -1`, then add 1.
3. Classify the tier (CONVENTIONS → Tiers). Write the tier and one sentence of reason.
4. If the tier is **trivial** or **simple**: stop this pipeline. Tell the human, and offer `write-issue`. Do not create an epic.
5. Create `docs/epics/EPIC-<id>-<slug>.md` from `.ai/templates/01-epic-intent.md`. Set `status: draft`, `tier: <tier>`.
6. Append a journal entry.

## Stage rules
| Stage | medium tier | complex tier |
|---|---|---|
| 1 Discovery | Brief only (sections 1–4 of the skill) | Full brief + PR/FAQ + a probe plan for the biggest unknown |
| 2 Shape | 2 shapes | 3 shapes |
| 3 Behaviors | Example Mapping → Gherkin | Same, plus a "questions" list that must be empty before the gate |
| 4 Review | 1 round, 3 roles | 2 rounds, 5 roles |

Run each stage by loading its skill and following it. After each stage:
1. Append a journal entry.
2. Show the human a 5-line summary of the stage output and the open questions.
3. Ask the stage's decision questions (each skill lists them). Wait for the answers. Write the answers into the epic.

## 4 → 5. Gate
1. Set `status: product_grilling`.
2. Give the human the gate checklist:
   - Problem and cost of doing nothing are clear.
   - Appetite is set and the chosen shape fits it.
   - No-gos and rabbit holes are listed.
   - Every behavior is a Gherkin scenario; no open questions remain.
   - Review findings are resolved or accepted in writing.
3. Stop. Only the human sets `status: product_approved`, `product_approved_by` and `product_approved_at`.

## 6. Hand-off
When the epic is `product_approved`, tell the human to start a **new session** with: `Load skill tech-design for docs/epics/EPIC-<id>-<slug>.md`.

## Budget
- Max 4 question rounds with the human per stage. If questions remain after that, write them under "Open Questions" and continue to the gate.
- Max 1 epic per run.

## Resume
If the epic already exists, read its run journal. Continue at the stage after the last journal entry. Do not repeat finished stages unless the human asks.
