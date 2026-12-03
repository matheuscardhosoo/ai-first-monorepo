---
name: shape
description: Shapes an epic the Shape Up way — sets the appetite (small batch or big batch), drafts 2–3 rough solution shapes as breadboards, lists rabbit holes and no-gos, and recommends one shape. Use as stage 2 of product-pipeline, or when asked to scope, size, cut or compare solution options for a defined problem.
---

# Shape (appetite → options → recommended shape)

Source: Ryan Singer, *Shape Up* (Basecamp, 2019), free at basecamp.com/shapeup. Read chapters 2–6 if a term is unclear.

Read `.ai/skills/CONVENTIONS.md` first. Input: an epic with a finished brief (section 1).

## Vocabulary
- **Appetite** — how much time the problem is worth. It is a budget, not an estimate. Fixed time, variable scope.
  - `small_batch` = max 2 weeks of team time (or max 10 agent sessions).
  - `big_batch` = max 6 weeks of team time (or max 30 agent sessions).
- **Shape** — a solution at the right level: rough (not a design), solved (the main parts connect), bounded (we know what is out).
- **Breadboard** — the flow in words: places (screens, endpoints, states), affordances (what the user can do in each place), connection lines (where each affordance leads).
- **Fat-marker sketch** — a sketch so coarse that it cannot show detail. In text: a 5–10 line ASCII box diagram or a bullet outline.
- **Rabbit hole** — a part that can eat the appetite. Each one gets a decision now.
- **No-go** — something we explicitly will not do in this epic.
- **Circuit breaker** — if the work does not fit the appetite, it stops. We reshape. We do not extend.

## Checklist
```
- [ ] 1. Appetite
- [ ] 2. Shapes A/B(/C)
- [ ] 3. Rabbit holes
- [ ] 4. No-gos
- [ ] 5. Comparison + recommendation
```

## Steps — fill section "2. Shape" of the epic
1. **Appetite.** Ask the human: "How much is this problem worth?" Offer `small_batch` and `big_batch`, recommend one, and give one reason.
2. **Shapes.** Write 2 shapes (medium tier) or 3 shapes (complex tier). Each shape must be a different approach, not the same approach with more scope. For each shape write:
   - One-line idea.
   - Breadboard: places → affordances → connections (bullet list).
   - Fat-marker sketch (text, ≤ 10 lines).
   - What it gives up, compared to the other shapes.
3. **Rabbit holes.** For the recommended shape, list each technical or design unknown that could eat the appetite. For each, write the decision that removes it (simplify, cut, or "spike: max N hours"). No technical design yet — name the risk, not the implementation.
4. **No-gos.** List what is out. Include the tempting extras the human mentioned.
5. **Comparison.** Table: shape × (fits appetite?, solves the targeted opportunity?, biggest risk, what users lose). Recommend one shape and say why in max 3 sentences.

## Decision questions for the human
- "Which shape do we take?" (A / B / C, recommended marked)
- "Do you accept these no-gos?" (Yes / Move item X in / Move item Y out)
- "Is the appetite still right after seeing the shapes?" (Keep / Reduce / Increase)

## Done when
Appetite set, one shape chosen by the human, rabbit holes have decisions, no-gos accepted. Journal entry appended.

## Budget
Max 2 question rounds. Max 1 page per shape.
