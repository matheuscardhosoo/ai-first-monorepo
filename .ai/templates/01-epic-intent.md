---
epic_id: "EPIC-[000]"
title: "[Epic Title]"
status: "draft" # draft | product_grilling | product_approved | in_execution | completed | cancelled
tier: "medium" # medium | complex  (trivial/simple work goes straight to an issue)
appetite: "" # small_batch (max 2 weeks / 10 agent sessions) | big_batch (max 6 weeks / 30 agent sessions)
behaviors_locked: false
owner: "[Product Owner]"
priority: "medium" # low | medium | high | critical
affected_domains: []
dependencies: [] # other EPIC ids that must finish first
product_approved_by: "" # set by a human only
product_approved_at: "" # set by a human only
---

# Epic: [Epic Title]

> No technical detail in this document (no frameworks, databases, protocols, file paths). Technical design goes in `docs/specs/`.

## 1. Brief  _(skill: discovery)_

### 1.1 Problem
[Who has the problem, when, and what it costs them. What happens if we do nothing for 6 months?]

### 1.2 Evidence
- [fact | belief] [source]

### 1.3 Users and current journey
- **Primary user:** [...]
- **Current steps and friction:** [...]

### 1.4 Outcome and metrics
- **Outcome:** Users can [...] without [...].
- **Metric:** [name] — baseline: [value | unknown — measure first] — target: [value]

### 1.5 Opportunities
- [ ] [user need/pain] ← targeted
- [ ] [user need/pain]

### 1.6 Assumptions and risks
| Assumption | If false | How to check | Cost of check |
|---|---|---|---|

### 1.7 PR/FAQ  _(complex tier only)_
[Press release + 5 FAQ items, or N/A — medium tier]

### 1.8 Probe plan  _(complex tier only)_
[Biggest unknown, smallest experiment, time-box — or N/A]

### Candidate solutions (parked)
- [solution ideas raised during discovery; evaluated in Shape]

## 2. Shape  _(skill: shape)_

### 2.1 Appetite
[small_batch | big_batch] — [reason]

### 2.2 Shapes
#### Shape A — [one-line idea]
- **Breadboard:** [place → affordances → connections]
- **Sketch:**
  ```
  [≤ 10 lines]
  ```
- **Gives up:** [...]

#### Shape B — [one-line idea]
[same structure]

### 2.3 Comparison and decision
| Shape | Fits appetite | Solves targeted opportunity | Biggest risk | What users lose |
|---|---|---|---|---|

**Chosen shape:** [A | B | C] — chosen by [human] on [date].

### 2.4 Rabbit holes
- [risk] → [decision: simplify | cut | spike max N hours]

### 2.5 No-gos
- [...]

## 3. Behaviors  _(skill: behaviors)_

### 3.1 Example map
- **Story:** As [user], I can [capability], so that [outcome].
- **Rules:** [...]
- **Open questions:** [must be empty, or owned and accepted]

### 3.2 Scenarios
```gherkin
Feature: [capability]
  Rule: [business rule]
    @B-[000]-1
    Scenario: [specific example]
      Given [state]
      When [one action]
      Then [observable outcome]
```

## 4. Impact map
- **Domains likely affected:** [names only, no files]
- **Other epics or teams affected:** [...]

## 5. Definition of done
- [ ] Every scenario in section 3 passes as an automated test.
- [ ] Metrics in 1.4 are measurable after release.
- [ ] Spec `docs/specs/SPEC-[000]-*.md` is `tech_approved`.

## 6. Review findings
[Written by skill review-panel]

## 7. Product Owner gate
_Only a human moves `product_grilling` → `product_approved`._
- [ ] Problem and cost of doing nothing are clear.
- [ ] Appetite set; chosen shape fits it.
- [ ] No-gos and rabbit holes listed.
- [ ] Behaviors locked; no open questions.
- [ ] Review blockers resolved or accepted in writing.

## Run journal
- [timestamp] · [skill] · [stage] · [what was done] · next: [...]
