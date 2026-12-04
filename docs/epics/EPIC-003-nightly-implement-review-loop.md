---
epic_id: "EPIC-003"
title: "Nightly run as a repo skill with an independent implement–review loop"
status: "product_approved" # draft | product_grilling | product_approved | in_execution | completed | cancelled
tier: "medium" # medium | complex  (trivial/simple work goes straight to an issue)
appetite: "small_batch" # small_batch (max 2 weeks / 10 agent sessions) | big_batch (max 6 weeks / 30 agent sessions)
behaviors_locked: true
owner: "Matheus"
priority: "high" # low | medium | high | critical
affected_domains: [".ai/skills", ".ai/scripts", ".ai/templates", ".github"]
dependencies: []
product_approved_by: "Matheus" # set by a human only
product_approved_at: "2026-12-04" # set by a human only
---

# Epic: Nightly run as a repo skill with an independent implement–review loop

> No technical detail in this document. Technical design goes in `docs/specs/SPEC-003-nightly-implement-review-loop.md`.

## 1. Brief  _(skill: discovery)_

### 1.1 Problem
The maintainer labels issues `ready` at night and reviews PRs in the morning. The nightly run is a long instruction text stored outside the repository. Nobody can review, version or test it like other process rules. Its PRs do not follow the PR pattern that chat sessions use. The only review is a self-review by the same agent that wrote the code. So the maintainer finds problems in the morning that a second reviewer would have found at night. If we do nothing for 6 months, morning review time grows with each new `ready` issue, and trust in night work drops.

### 1.2 Evidence
- [fact] The nightly instructions are about 1,000 words in the scheduled task, not in the repository (scheduled task "Nightly: implement ready issues").
- [fact] 3 of 3 sampled nightly PRs (#27, #29, #31) deviate from the chat PR pattern (#21, #24): headings "Summary"/"Acceptance" instead of "What changed"/"Acceptance criteria", a different footer, a session link in the body, ad hoc sections.
- [fact] #29 sets the cheapest model tier for the implementation persona. #27, lower in the same stack, says no implementation below the mid tier. Self-review did not catch the conflict.
- [fact] #29 was handed off with `make verify` partly failing locally (`[~]` item). CI was green.
- [fact] The 5 nightly PRs form one stack 5 levels deep (#27 ← #28 ← #29 ← #30 ← #31). The main overlap is generated index files and the Makefile, not real dependencies.
- [fact] A model that critiques its own reasoning without external feedback often does not improve and can get worse (Huang et al., ICLR 2024).
- [belief] An independent reviewer with fresh context finds problems that self-review misses (CriticBench, Lin et al., ACL 2024; Anthropic evaluator–optimizer pattern).

### 1.3 Users and current journey
- **Primary user:** the maintainer (Product Owner and architect), in the morning.
- **Current steps and friction:** open each stacked PR → read a body with a different structure each time → re-check acceptance and gates → find issues → comment → wait for the next night. No record shows what the agent already checked or how sure it is.

### 1.4 Outcome and metrics
- **Outcome:** The maintainer can review night PRs that an independent reviewer already checked, with a traced review history and one readiness score, without reading a free-form body.
- **Metric:** PR body conformance — baseline: 0 of 3 sampled — target: 100% of nightly PRs.
- **Metric:** Findings the maintainer raises on a PR already marked ready (escaped findings) — baseline: unknown — measure first — target: down 50% after 4 weeks (estimate).
- **Metric:** Reviewer findings the maintainer marks "not useful" (effective false-positive rate) — baseline: unknown — target: < 20% (estimate).
- **Metric:** Issues that reach READY or NEEDS-HUMAN per night — baseline: 5 PRs on 2026-12-04 (no loop) — target: ≥ 3 (estimate; the loop costs more per issue).
- **Metric:** Size of the scheduled-task instruction — baseline: about 1,000 words — target: ≤ 120 words.

### 1.5 Opportunities
- [x] The nightly process lives in the repo, so it is reviewed and versioned like other rules ← targeted
- [x] Each PR gets an independent review before the maintainer sees it ← targeted
- [x] The maintainer sees one readiness verdict and the reasons ← targeted
- [x] Every PR body has the same structure ← targeted
- [ ] Shorter stacks, so a merge does not force 4 rebases ← targeted (small)
- [ ] Use a reviewer from another vendor (parked: needs new credentials)

### 1.6 Assumptions and risks
| Assumption | If false | How to check | Cost of check |
|---|---|---|---|
| A second reviewer finds real problems, not noise | Loop adds cost and noise | Track "not useful" marks for 2 weeks | Low |
| The usage budget covers about 2× more agent work per issue | Fewer issues per night | Compare issues done per night for 1 week | Low |
| Evidence-based severity is more stable than self-rated confidence | Score is noisy | Re-review 5 PRs twice; compare verdicts | Low |
| Loop rounds converge in max 3 rounds | PRs stay draft | Count rounds per PR | Low |

### 1.7 PR/FAQ
N/A — medium tier.

### 1.8 Probe plan
N/A — medium tier.

### Candidate solutions (parked)
- Cross-vendor reviewer through a tool connection.
- Multi-reviewer vote for every PR (cost too high for every PR; keep for high-risk PRs).

## 2. Shape  _(skill: shape)_

### 2.1 Appetite
small_batch — process and tooling change in one area. Max 10 agent sessions.

### 2.2 Shapes
#### Shape A — Repo skill + loop in the orchestrator + scored review (recommended)
- **Breadboard:** scheduled task (short) → nightly skill → queue → per issue: implementer → gates → reviewer → score → (fix → re-review)* → ready PR or needs-human → morning report.
- **Sketch:**
  ```
  for issue in queue:
    implement → draft PR (template)
    repeat max 3:
      gates green? → independent review → score
      READY → mark ready; NEEDS-HUMAN → stop; else fix blocking findings
  ```
- **Gives up:** cross-vendor review; full auto-merge.

#### Shape B — Same as A, but review only at the end (no loop)
- **Breadboard:** implement → PR → one independent review posted → human.
- **Gives up:** agent fixes before the morning; the maintainer still fixes simple findings.

#### Shape C — Move the review to a PR-triggered workflow
- **Breadboard:** nightly opens PR → PR event starts a reviewer run → reviewer posts.
- **Gives up:** one budget and one report per night; adds event wiring and a second scheduled task.

### 2.3 Comparison and decision
| Shape | Fits appetite | Solves targeted opportunity | Biggest risk | What users lose |
|---|---|---|---|---|
| A | Yes | All | Loop cost per issue | Cross-vendor review |
| B | Yes | Partly (no fixes) | Morning work stays high | Night fixes |
| C | No (2 triggers) | All | Two runs fight for budget and state | Simple ops |

**Chosen shape:** A — chosen by Matheus on 2026-12-04 (in chat, "Approve defaults").

### 2.4 Rabbit holes
- Score weights tuned forever → simplify: fixed initial weights, change only by ADR after calibration data.
- Reviewer asks for scope outside the issue → cut: such findings become follow-ups, never loop fixes.
- Loop never converges → cut: max 3 review rounds and a no-progress stop.

### 2.5 No-gos
- No automatic approve or merge. The maintainer merges.
- No model below the mid tier for implementation or review.
- No change to CI gates to make the loop pass.

## 3. Behaviors  _(skill: behaviors)_

### 3.1 Example map
- **Story:** As the maintainer, I can open a nightly PR and see an independent review history and a readiness verdict, so that I review faster and trust night work.
- **Rules:** (R1) The nightly process is defined in the repo. (R2) An agent that did not write the change reviews it. (R3) Each review round is posted on the PR. (R4) Blocking findings are fixed or the PR stays draft. (R5) The loop stops in max 3 rounds. (R6) Every PR body follows one template. (R7) The verdict comes from a fixed rule, not from free judgment.
- **Open questions:** none (answered in section 6).

### 3.2 Scenarios
```gherkin
Feature: Nightly implement–review loop

  Rule: The nightly process is defined in the repo
    @B-003-1
    Scenario: The scheduled task only points to the repo skill
      Given the nightly scheduled task
      When the maintainer reads its instruction
      Then it names the nightly skill and the run mode
      And it has max 120 words

  Rule: An independent agent reviews each change
    @B-003-2
    Scenario: Review starts only after the gates pass
      Given an implementer pushed a change for issue 40
      And the full gate check fails
      When the round ends
      Then no review is requested
      And the implementer gets the gate failure

    @B-003-3
    Scenario: The reviewer is not the implementer
      Given the gates pass for issue 40
      When the loop requests a review
      Then a new agent with no implementation history reviews the change
      And the review is posted on the PR as round 1 of max 3

  Rule: The verdict comes from a fixed rule
    @B-003-4
    Scenario: A confirmed blocker keeps the PR in draft
      Given round 1 has one blocker finding with command evidence
      When the score is computed
      Then the verdict is FIX
      And the PR stays draft

    @B-003-5
    Scenario: Only minor findings remain
      Given round 2 has 2 minor findings and no blocker or major finding
      And the score is at or above the threshold for the change risk
      When the score is computed
      Then the verdict is READY
      And the PR is marked ready for review with the minor findings listed

    @B-003-6
    Scenario: A suspected blocker does not block
      Given a blocker finding with no command evidence and no code trace
      When the score is computed
      Then the finding is listed as a question for the maintainer
      And it does not change the verdict

  Rule: The loop is bounded
    @B-003-7
    Scenario: Rounds run out
      Given round 3 still has a blocking finding
      When the loop ends
      Then the PR stays draft with the label needs-human
      And the morning report names the open findings

    @B-003-8
    Scenario: A fixed finding comes back
      Given the implementer marked finding F1 as fixed in round 1
      And the round 2 review reports F1 as open again
      When the loop checks progress
      Then the loop stops with NEEDS-HUMAN

    @B-003-12
    Scenario: Open loops finish before new issues start
      Given issue 40 has an open loop at round 2
      And issue 41 is NEW
      When the nightly run picks the next work
      Then it continues the loop of issue 40 first

    @B-003-9
    Scenario: A large fix leaves the loop
      Given a blocking finding whose fix needs files outside the plan
      When the loop plans fixes
      Then the loop does not fix it
      And the verdict is NEEDS-HUMAN

  Rule: PR bodies follow one template
    @B-003-10
    Scenario: A body that misses a required section is rejected before posting
      Given a PR body with no "Acceptance criteria" section
      When the body check runs
      Then it fails and names the missing section

  Rule: Stacks stay short
    @B-003-11
    Scenario: Shared generated files do not force a stack
      Given 2 ready issues that only share generated index files
      When the queue picks base branches
      Then both issues use the default branch as base
```

## 4. Impact map
- **Domains likely affected:** agent skills, agent scripts, templates, repository settings for PRs.
- **Other epics or teams affected:** none.

## 5. Definition of done
- [ ] Every scenario in section 3 passes as an automated test or a recorded command.
- [ ] Metrics in 1.4 are measurable after release.
- [ ] Spec `docs/specs/SPEC-003-nightly-implement-review-loop.md` is `tech_approved`.

## 6. Review findings (2026-12-04)
`review-panel`, mode product, medium tier (Contrarian, Premortem, Simplifier), run inline. Tech findings are in SPEC-003 section 8.

| id | severity | role | location | finding | suggestion | response |
|---|---|---|---|---|---|---|
| P1 | major | Contrarian | 1.6, 2.2 | The loop costs about 2–3× more per issue. Fewer issues get done per night. | Finish open loops before new issues; report issues done per night. | accepted — @B-003-12; metric added to 1.4 |
| P2 | major | Premortem | @B-003-8 | "Score not higher" stops a loop that fixed old findings but found a new real one. | Stop only when a fixed finding comes back. | accepted — @B-003-8 rewritten |
| P3 | major | Premortem | 1.4 | Agent reviews post with the maintainer's own login. Agent and human reviews look the same, so "escaped findings" cannot be counted. | Mark every agent review with a fixed header. | accepted — SPEC-003 2.4 |
| P4 | minor | Premortem | 1.4 | The maintainer may not mark findings useful or not useful, so calibration gets no data. | Count only marked findings; the morning report shows the unmarked count. | accepted — SPEC-003 2.6 |
| P5 | minor | Simplifier | 2.2 | The calibration report is not needed in the first week. | Ship it last, after 2 weeks of data. | accepted — S6 stays last |

Gate decisions (Matheus, 2026-12-04, in chat):
1. Shape: A.
2. Reviewer model: stronger than the implementer. Never below Sonnet.
3. Max review rounds: 3.
4. A READY verdict marks the PR ready for review automatically. Every other verdict keeps it draft.

## 7. Product Owner gate
_Only a human moves `product_grilling` → `product_approved`._
- [x] Problem and cost of doing nothing are clear.
- [x] Appetite set; chosen shape fits it.
- [x] No-gos and rabbit holes listed.
- [x] Behaviors locked; no open questions.
- [x] Review blockers resolved or accepted in writing.

## Run journal
- 2026-12-04T13:30Z · product-pipeline · brief + shape + behaviors · Reviewed the scheduled task and PRs #21, #24, #27–#31; wrote brief, 3 shapes, 11 behaviors · next: maintainer answers the 4 gate questions, then review-panel
- 2026-12-04T14:10Z · product-pipeline · gate questions + review-panel · Matheus chose shape A with defaults; panel found 4 major/minor items, all accepted; added @B-003-12, rewrote @B-003-8 · next: maintainer ticks the PO gate and sets product_approved
- 2026-12-04T14:30Z · product-pipeline · PO gate · Matheus approved in chat ("Approve both gates"); status product_approved, behaviors locked · next: file AIF-27, AIF-28, AIF-29
