---
spec_id: "SPEC-[000]"
epic_id: "EPIC-[000]"
title: "[Spec title]"
status: "draft" # draft | tech_grilling | tech_approved | implemented
target_paths: [] # e.g. ["packages/auth", "apps/api-gateway"]
adrs: [] # e.g. ["docs/adr/0004-token-storage.md"]
tech_approved_by: "" # set by a human only
tech_approved_at: "" # set by a human only
---

# Spec: [title]

> Every component traces to a locked behavior id (`@B-...`) in the epic. Delete any component that does not.

## 1. Context, goals, non-goals
- **Context:** [2–4 sentences; link the epic]
- **Goals (behaviors covered):** @B-[000]-1, @B-[000]-2, ...
- **Non-goals:** [epic no-gos + technical non-goals]

## 2. Design

### 2.1 Placement
[`packages/<name>` vs `apps/<name>` — and why]

### 2.2 Public contracts
```typescript
// typed interfaces / schemas exported by this change
```

### 2.3 Main flow
```mermaid
sequenceDiagram
    participant U as User
    participant A as App
    participant D as Domain package
    U->>A: action
    A->>D: contract call
    D-->>A: result
```

### 2.4 Data ownership
[Which domain owns which data; who can write it]

### 2.5 Traceability
| Component | Behaviors |
|---|---|

## 3. Alternatives considered
| Alternative | Why it lost |
|---|---|

## 4. Failure modes
| Failure | Impact | Detection | Mitigation |
|---|---|---|---|

## 5. Security
- **AuthN / AuthZ:** [...]
- **Input validation:** [...]
- **Secrets and data exposure:** [...]
- **LLM features (if any):** prompt injection handling; which leg of the lethal trifecta is removed.

## 6. Decisions (ADRs)
- [docs/adr/NNNN-slug.md — Proposed | Accepted]

## 7. Vertical slices
| Slice | Behaviors | Domains | Likely files | Depends on | Tier | Issue |
|---|---|---|---|---|---|---|
| S1 | @B-[000]-1 | packages/x | ... | — | simple | #[n] |

INVEST check: every slice is Independent, Negotiable, Valuable, Estimable, Small (≈ 1 agent session), Testable.

## 8. Review findings
[Written by skill review-panel, mode: tech]

## 9. Architect gate
_Only a human moves `tech_grilling` → `tech_approved`._
- [ ] Every behavior is covered by a slice.
- [ ] Every slice passes INVEST.
- [ ] ADRs written for costly-to-reverse decisions.
- [ ] Review blockers resolved or accepted in writing.

## Run journal
- [timestamp] · [skill] · [stage] · [what was done] · next: [...]
