---
name: behaviors
description: Turns a chosen shape into locked acceptance behaviors — runs Example Mapping (rules, examples, questions) and writes declarative Gherkin scenarios that tests and issues will use. Use as stage 3 of product-pipeline, or when asked for acceptance criteria, BDD scenarios, Given/When/Then, or requirements for a feature.
---

# Behaviors (Example Mapping → Gherkin)

Sources: Dan North, "Introducing BDD" (2006); Matt Wynne, "Introducing Example Mapping" (2015); Gojko Adzic, *Specification by Example* (2011); Cucumber Gherkin reference.

Read `.ai/skills/CONVENTIONS.md` first. Input: an epic with a chosen shape (section 2).

## Checklist
```
- [ ] 1. Example map
- [ ] 2. Gherkin scenarios
- [ ] 3. Quality check
- [ ] 4. Human locks the behaviors
```

## 1. Example map
For the chosen shape, write four lists:
- **Story** — one line: "As <user>, I can <capability>, so that <outcome>."
- **Rules** — the business rules (max 8). If you need more than 8, the epic is too big: tell the human and suggest a split.
- **Examples** — 1–3 concrete examples per rule, with real values ("a cart with 3 items and a 10% coupon"). Include at least 1 failure or edge example per rule.
- **Questions** — every unknown you found. Do not answer them yourself.

Ask the human the questions (max 4 per round). Turn each answer into a rule or an example.

## 2. Gherkin scenarios — fill section "3. Behaviors" of the epic
Write one `Scenario` per example. Group by rule with `Rule:` blocks.
```gherkin
Feature: <capability>
  Rule: <business rule>
    Scenario: <specific example, in user words>
      Given <state, in domain terms>
      When <one user or system action>
      Then <observable outcome>
```
Style rules:
- Declarative, not imperative. Write "When the customer pays the order", not "When I click the Pay button".
- One `When` per scenario. One behavior per scenario.
- Concrete values. No "some", "valid", "correct".
- No technical words (no HTTP, tables, classes).
- Give each scenario an id tag: `@B-<epic>-<n>` (for example `@B-003-4`). Tests and issues reference these ids.

## 3. Quality check (INVEST-style, per scenario)
Fix any scenario that fails one of these:
- Can a tester decide pass/fail without asking anyone?
- Does it test one behavior only?
- Is every value concrete?
- Does it fit the appetite and the no-gos?

## 4. Lock
1. List the scenarios to the human with the question: "Lock these behaviors?" (Lock / Change scenario X / Add a scenario).
2. After "Lock": add `behaviors_locked: true` to the epic frontmatter. After lock, change behaviors only with a new human decision written in the journal.

## Done when
Questions list is empty (or each remaining question has a written owner and is accepted as open by the human). Behaviors locked. Journal entry appended.

## Budget
Max 3 question rounds. Max 25 scenarios per epic — more means the epic must split.
