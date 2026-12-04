---
title: Life of a change
nav_order: 3
---

# Life of a change

This page follows one made-up feature from idea to merge: **"Let users reset a forgotten password."** At each stage you see who acts, which skill runs, which file comes out, and what you, the human, do.

The exact phase rules are in the [SDLC reference](../sdlc.md).

## The road at a glance

| # | Stage | Who works | Skill | Output | Human gate |
|---|---|---|---|---|---|
| 0 | Sort the request | agent | (from the conventions) | a tier: trivial, simple, medium or complex | — |
| 1 | Define the problem | agent (`product-manager` runs its `discovery` step) | `product-pipeline` | `docs/epics/EPIC-…md` | Product Owner sets `product_approved` |
| 2 | Design the solution | `staff-architect` agent | `tech-design` | `docs/specs/SPEC-…md`, ADRs, GitHub issues | Architect sets `tech_approved` |
| 3 | Pick what runs next | agent | `triage-issues` | a proposed order | Maintainer adds the `ready` label |
| 4 | Build it | `senior-engineer` agent | `implement-issue` | `docs/plans/PLAN-…md`, code, tests, PR | — |
| 5 | Review it | `gatekeeper` agent | `review-pr` | review with findings | — |
| 6 | Get it merged | agent | `pr-lifecycle` | green CI, every comment answered | Maintainer merges |

## Stage 0: sort the request

You tell the agent: *"Users keep asking support to reset passwords. Let them do it themselves."*

The agent sorts it by size. Password reset touches the API, the web app and the auth package (3 domains), and there are several ways to do it. So it is **medium**, which means a short Epic first.

A typo fix would be **trivial**: the agent writes a short issue with `write-issue`, and you go straight to stage 3.

## Stage 1: define the problem (no technical words allowed)

The `product-pipeline` skill runs four steps, each one writing into the same Epic file:

1. **Discovery.** What is the problem? What is the evidence? Who suffers? What happens if we do nothing? How do we measure success?
2. **Shaping.** How much time is this worth (the *appetite*)? The agent sketches 2 or 3 rough solutions, lists the traps and the things we will *not* do, and recommends one.
3. **Behaviors.** The chosen solution becomes acceptance scenarios that everyone can read:
   ```gherkin
   Scenario: Reset link expires
     Given a user asked for a reset link 2 hours ago
     When they open the link
     Then they see "This link has expired"
     And they can ask for a new link
   ```
   These scenarios are then **locked**. Tests will be written from them later.
4. **Review panel.** Six critics attack the Epic before you see it.

**Your move as Product Owner.** Read the Epic. You may ask for changes, or set `status: product_approved`. Only a human sets that value.

## Stage 2: design the solution

A fresh session runs `tech-design`. It reads **only** the approved Epic and the rules of the affected domains. It writes:

- a **Spec**: goals, non-goals, options that were rejected and why, what can go wrong and how the system reacts, and the contracts between domains;
- **ADRs** for decisions worth remembering (for example "reset tokens are single-use and expire after 1 hour");
- **vertical slices**: thin end-to-end pieces, each tied to some of the locked scenarios. Each slice becomes one GitHub issue (`write-issue`).

**Your move as Architect.** Read the Spec. Ask for changes, or set `status: tech_approved`.

## Stage 3: choose what runs next

The `triage-issues` skill checks each issue: is it complete, is it a duplicate, what does it depend on? It proposes an order.

**Your move.** Add the `ready` label to the issues an agent may start. The label is the "go" signal. Without it, no agent writes code.

## Stage 4: build it

A fresh session gets one issue number and runs `implement-issue`:

1. Checks the `ready` label. No label, no work.
2. Creates a branch from a fresh `master`.
3. Writes a **plan** with the exact files it will change, and runs `make check-locks`. If another agent holds one of those files, it stops and asks you.
4. Writes the **tests first**, one per scenario, and watches them fail.
5. Writes the code until the tests pass. If the same failure survives **2 attempts**, it stops, rolls back and asks you.
6. Runs `make verify`.
7. Reviews its own diff, then opens a pull request. The PR body has a proof (a command and its output) for each acceptance item.
8. Marks the plan `completed`, which releases the locks.

## Stage 5: review it

A **different** agent runs `review-pr` with a fresh context. It checks the change against the issue, the scenarios, the Spec, the locks and the architecture rules. It looks for scope creep, missing tests, security problems, boundary violations and performance traps. It answers **APPROVE-RECOMMENDED** or **CHANGES-REQUESTED**, with file and line for each finding.

## Stage 6: get it merged

The `pr-lifecycle` skill keeps the PR moving. It reads CI failures and decides if they are flaky, infrastructure or real. It answers every review comment with a fix or a reason, and keeps the branch up to date with `master`.

**Your move.** Merge. Agents never merge, never approve their own PRs, and never push to `master`.

## Side roads

```mermaid
flowchart LR
    M["✅ merged"] -->|"a bug appears"| B["debug-rca<br/>reproduce → fix → RCA → lesson"]
    M -->|"every few weeks"| A["tech-debt-audit<br/>score one domain"]
    M -->|"time to ship"| R["release<br/>changelog + draft release"]
    B -->|"a bigger problem"| E["back to stage 0"]
    A -->|"follow-up issues"| E
```

- **A bug.** `debug-rca` starts with a test that reproduces the bug. It tests max 3 hypotheses, applies the smallest fix, writes a root-cause analysis with "five whys" in `docs/rca/`, and adds a dated lesson to `docs/knowledge/lessons-learned.md`.
- **A health check.** `tech-debt-audit` reads one domain without changing it, scores it, writes `docs/evals/EVAL-…md`, and proposes follow-up issues for you to approve.
- **A release.** `release` groups merged PRs into a changelog, proposes the next version number, and drafts a GitHub release for you to publish.

## Night mode (in progress)

You can label issues `ready` in the evening and let a scheduled agent implement them overnight, one pull request per issue. In the morning you review and merge. [EPIC-003](../epics/EPIC-003-nightly-implement-review-loop.md) moves this night run into the repository as a skill, adds an independent reviewer to it, and gives each PR a readiness score.
