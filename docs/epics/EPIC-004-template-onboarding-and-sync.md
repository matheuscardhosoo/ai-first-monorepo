---
epic_id: "EPIC-004"
title: "Onboard new repositories from the template and keep them up to date"
status: "product_approved" # draft | product_grilling | product_approved | in_execution | completed | cancelled
tier: "medium" # medium | complex  (trivial/simple work goes straight to an issue)
appetite: "small_batch" # small_batch (max 2 weeks / 10 agent sessions) | big_batch (max 6 weeks / 30 agent sessions)
behaviors_locked: true
owner: "Matheus"
priority: "high" # low | medium | high | critical
affected_domains: [".ai/scripts", ".ai/skills", ".github", "docs/guide", "Makefile"]
dependencies: []
product_approved_by: "Matheus" # set by a human only
product_approved_at: "2026-12-05" # set by a human only
---

# Epic: Onboard new repositories from the template and keep them up to date

> No technical detail in this document. Technical design goes in `docs/specs/SPEC-004-*.md`.

## 1. Brief  _(skill: discovery)_

### 1.1 Problem
A person creates a product repository from this template. Today they must follow a 7-step manual guide of about 1 hour. The guide asks them to delete example domains and this template's own work history, rewrite links, and rebuild the search evals. A missed step leaves foreign epics, plans and backlog items in the new product. Agents then read that history as truth about the product. After creation, the product repository is frozen at the template of that day. The template changes fast, and no path exists to bring improvements to products. If we do nothing for 6 months, every product repository drifts. Fixes to gates, skills and scripts reach no product. The maintainer either stops improving the template or ports each fix by hand to every product.

### 1.2 Evidence
- fact — The manual guide has 7 steps and states "plan about 1 hour". (the "Use it for a new project" guide page)
- fact — The template tracks 251 files. A first count puts them in groups: 72 template-history files, 4 example domains, about 150 shared-machinery files, and 17 files with mixed or product-owned content (root rules files, README, CHANGELOG, generated domain map and index, guide config and home page, the GitHub facts in the shared skill, the agent server list, nightly settings, lessons, eval questions and baseline, the pull request template). (count on 2026-12-05)
- fact — 32 shared-machinery files cite template history ids (for example "SPEC-AIF-12", "PLAN-AIF-21-01", "AIF-07"). After a clean-up these citations point to nothing.
- fact — The template's owner and repository name are written in 7 guide and README files.
- fact — In the last 30 days the template got 145 commits on master. They touched 159 distinct files in the shared machinery.
- fact — The template has no release tags. A product repository cannot say which template version it started from.
- fact — The platform's "use this template" button copies files only. It does not copy issues, pull requests, releases or labels.
- fact — Known adopters today: 1 (the maintainer, for a next product that waits for this epic).
- belief — Product repositories will change shared machinery files rarely, so most updates apply without conflict.

### 1.3 Users and current journey
- **Primary user:** the repository owner who starts a new product from the template (today: the maintainer, soon others). Secondary user: the coding agent that works in the product repository.
- **Current steps and friction:**
  1. Create the repository from the template. → Friction: the new repository contains all template history.
  2. Decide what to keep and delete it by hand. → Friction: the keep/delete line is only in a guide table, and it is easy to miss items.
  3. Rewrite the owner and links. → Friction: search by hand; the docs check finds broken links only after the delete.
  4. Rewrite the eval questions and the baseline. → Friction: the full check fails until this is done, with no clear message why.
  5. Install hooks and agent config, create labels. → Friction: separate commands, easy to forget.
  6. Weeks later, the template gets a fix. → Friction: no way to see it, no way to take it, so the owner copies files by hand or not at all.

### 1.4 Outcome and metrics
- **Outcome:** Owners can start a clean product repository from the template, and later take template releases, without manual file surgery and without losing their own changes.
- **Metric:** Owner time from "repository created" to "full check passes" — baseline: about 60 min (estimate from the guide; measure on the first real product) — target: max 10 min.
- **Metric:** Template leftovers after onboarding (history files, example domains, template owner links, template history ids in shared files) — baseline: 72 + 4 + 7 + 32 — target: 0.
- **Metric:** Template releases taken — a release counts as "taken" when its proposal is merged or explicitly declined by the owner — baseline: 0 (not possible today) — target: every release taken within 14 days of the owner running the update. Local changes lost by an update — target: 0.
- **Metric:** Release freshness in the template — days since the latest release, shown with the count of unreleased shared changes — baseline: no release — target: measured from the first release on; the PO sets a target after 2 releases.

### 1.5 Opportunities
- [x] Start a product repository that contains only what the product needs. ← targeted (slice 1)
- [x] Take template improvements without losing local changes. ← targeted (slice 2)
- [ ] Know which template version a repository runs and what changed since.
- [ ] Choose which updates and which files to keep local, as a standing setting.
- [ ] Let the template maintainer see if a release breaks product repositories.

### 1.6 Assumptions and risks
| Assumption | If false | How to check | Cost of check |
|---|---|---|---|
| A clear line exists between shared machinery and product content. | Updates conflict all the time, or overwrite product content. | Done (1.2): 17 of 251 files are mixed or product-owned. The spec gives each file exactly one owner. | Done |
| Product repositories edit shared machinery rarely. | Most updates need manual conflict work, and owners stop taking them. | Count conflicts in the first 2 update proposals of the first product. | Low, after slice 2 |
| The maintainer cuts versioned template releases with notes. | No "when it makes sense" signal; updates carry half-done work. | The first release exists before slice 2 starts (precondition). Release freshness metric in 1.4. | Low (release skill exists) |
| Owners create repositories with the template button (fresh history). | Onboarding must also handle a full clone with template history. | 1 known adopter uses the button. | Done |

### 1.7 PR/FAQ
N/A — medium tier.

### 1.8 Probe plan
N/A — medium tier.

### Candidate solutions (parked)
- One classification list for every template file, used by both onboarding and updates.
- A scheduled job that proposes template updates as a change for review.
- An external project-generator tool that creates and updates projects from a template.
- Keep the template as a second history in the product repository and merge its tagged releases.

### 1.9 Decision: template history stays in the template
Product repositories never receive the template's own work records: epics, specs, plans, backlog, triage reports, evals, incident reports and run journals. Reasons:
- Agents read these folders as facts about the product. Triage, the nightly queue, the lock check and context search all read them.
- Ids collide. The template's "EPIC-003" or "AIF-21" would sit next to the product's own records with the same ids.
- The status page would show foreign work as the product's work.
- The issues themselves never travel: the platform does not copy them, so a product repository starts at issue #1.

The template keeps all of it. The template is the living example of the process, and its guide links to it. A product repository keeps the empty folders with their READMEs, so the process still works on day 1. Shared machinery must not cite template history ids (rule 3). Decision Q1 (3.3): the decision records that explain the shared machinery also stay in the template, and the guide links to them.

## 2. Shape  _(skill: shape)_

### 2.1 Appetite
small_batch — The machinery exists, and the manual guide already lists the steps. The work is two slices, in this order:
- **Slice 1 — clean start (max 5 sessions):** the file map and its check, removal of history ids from shared files, onboarding, the first template release, the new guide page.
- **Slice 2 — updates on demand (max 5 sessions):** the update command and its proposal.

**Cut line:** if slice 1 uses more than 5 sessions, slice 2 does not start in this epic. It moves to a new epic, reshaped with the data from slice 1. If slice 2 hits its limit before combining local changes works, ship it as a report of template changes per file (no automatic combine), and defer the combine.

### 2.2 Shapes
#### Shape A — One file map drives both onboarding and updates (built into the template)
- **Breadboard:**
  - Template → *file map*: every file is "shared", "starter" (product owns it after day 1), "example" or "template history".
  - New repository → *onboard command* → asks name, owner, description, issue key prefix → shows the files it will delete and change → deletes example and history files, rewrites identity, records the template version → runs the full check.
  - Product repository → *update command* (on demand) → finds the latest template release newer than the recorded version → combines template changes with local changes in shared files only → opens or refreshes one proposal with the release notes, a conflict list and a manual-change list → human reviews and merges.
  - Template → *full check* fails when a file is not in the map, or when a shared file cites template history.
- **Sketch:**
  ```
  [template vX] --file map--> onboard --> [product @vX] --(owner works)--> [product @vX + local]
       |                                                                     ^
  [template vY] ---- update: shared files only, combine with local ---------+--> 1 proposal (human merges)
  ```
- **Gives up:** We build and maintain the onboarding and update commands ourselves. The engine that combines changes is a spec decision (rabbit hole 1).

#### Shape B — Adopt an external project-generator tool
- **Breadboard:**
  - Template → restructured into the tool's format, with its question file and exclude list.
  - Owner → runs the tool's "create" with answers → gets a product repository without examples and history.
  - Owner → runs the tool's "update" → the tool replays the template at the new version and combines changes.
- **Sketch:**
  ```
  generator create <template>@vX --> [product @vX + answers file]
  generator update --> replay vX and vY --> combine --> local changes (owner commits)
  ```
- **Gives up:** The template button stops being the entry point. Every owner and agent must install one more tool. The template must change its own layout to fit the tool, so the template is no longer a plain working repository. Repositories already created with the button need a manual conversion. No proposal for review: the owner runs it by hand.

### 2.3 Comparison and decision
| Shape | Fits appetite | Solves targeted opportunity | Biggest risk | What users lose |
|---|---|---|---|---|
| A | Yes, with the cut line in 2.1 | Both: clean start and updates | Combining changes has edge cases (renames, deletes) | Nothing; the template button stays |
| B | Doubtful: restructuring the template eats the appetite | Both, but updates are manual only | The template stops being a plain working repository | Template button, no new tool |

**Recommended shape:** A — It keeps the template button and the template as a working repository. One map serves onboarding, updates and a new check. Shape B's update engine stays a candidate engine inside A (rabbit hole 1). — **Chosen by:** Matheus on 2026-12-05.

### 2.4 Rabbit holes
- How to combine template changes with local changes (own logic, a merge of the tagged template range filtered by the map, or the update part of an external tool) → spike: max 2 hours in the spec. The spec records the choice and why.
- Files with mixed ownership (17 found, see 1.2) → simplify: each file has exactly one owner. The spec splits mixed files, or marks them "starter" so updates never touch them.
- A shared change needs a matching change in a starter file (for example a new command that the root rules file must mention) → simplify: the release notes declare it, and the proposal lists it under "Needs manual change" (B-004-15).
- Shared files cite template history ids (32 files) → now a slice 1 deliverable with its own check (rule 3), not a hidden prerequisite.
- The full check after onboarding depends on eval questions about deleted example domains → decided: the starting eval set covers the shared packages, and is never empty (B-004-8). The spec writes the questions.
- Files renamed or moved by the template → simplify: treat as "delete + add". Cut rename detection.
- Both sides changed the same lines → never resolve on our own. Mark the conflict in the proposal and list it at the top.
- A release changes the file map itself → spike: max 2 hours in the spec.
- Repositories created before this epic have no recorded version → simplify: the guide tells the owner to record the starting version by hand once. Cut automatic detection.

### 2.5 No-gos
- No automatic merge of template updates, and no auto-merge setting on a proposal. A human always merges.
- No scheduled update in this epic. The owner runs the update on demand. Revisit after 3 adopters.
- No standing per-file opt-out list. The owner drops unwanted changes in the proposal review.
- No path to send product changes back to the template.
- No template history, example domains, issues or pull requests in product repositories, at onboarding or at update.
- No changes on the code host by onboarding. It prints the human-only steps (labels, branch protection, merge style).
- No migration of product content when the template moves a folder. Release notes describe the manual step.
- No graphical wizard. Terminal questions, or answers given up front, only.

## 3. Behaviors  _(skill: behaviors)_

### 3.1 Example map
- **Story:** As a repository owner, I can turn a fresh copy of the template into a clean product repository and later take template releases, so that my product starts clean and keeps the template's improvements without losing my changes.
- **Rules:**
  1. Every template file belongs to exactly one group in the file map.
  2. A template release is published only when the file map and the full check are green.
  3. Shared files never cite template history ids.
  4. Onboarding removes example domains and template history, and keeps each history folder with its README.
  5. Onboarding sets the product identity and records the template version, after it shows what it will change.
  6. Onboarding ends with a passing full check with a non-empty eval set, and never deletes the owner's work.
  7. An update proposes the latest published release, changes only shared files, and keeps local changes.
  8. An update keeps at most one open proposal, and the proposal passes the product's own gates.
- **Open questions:** none. Q1–Q4 answered by the Product Owner on 2026-12-05 (see 3.3).

### 3.2 Scenarios
```gherkin
Feature: Keep the template ready to be copied and updated

  Rule: Every template file belongs to exactly one group
    @B-004-1
    Scenario: An unmapped file fails the template's full check
      Given the maintainer adds a new script to the template
      And the script is in no group of the file map
      When the full check runs in the template
      Then the check fails and names the new script

  Rule: A release is published only from a green template
    @B-004-2
    Scenario: A release is refused while the full check fails
      Given the template's full check fails on master
      When the maintainer prepares release v0.2.0
      Then the release is not published
      And the maintainer sees the failing check

  Rule: Shared files never cite template history ids
    @B-004-3
    Scenario: A history id in a shared file fails the template's full check
      Given a shared script cites "SPEC-AIF-12" in its help text
      When the full check runs in the template
      Then the check fails and names the script and the id

Feature: Onboard a product repository from the template

  Rule: Onboarding removes example domains and template history
    @B-004-4
    Scenario: Example domains and template history are removed
      Given a new repository created from template release v0.1.0
      And it contains the example domains "web", "api-gateway", "auth" and "database"
      And it contains 3 template epics, 36 template plans and 22 backlog files
      When the owner runs onboarding
      Then the 4 example domains no longer exist
      And the shared packages "common", "context-router" and "agent-evals" still exist
      And the epics, specs, plans, backlog, evals and incident folders each contain only their README

  Rule: Onboarding sets the identity and records the version, after a preview
    @B-004-5
    Scenario: The owner sees the changes before any file changes
      Given a new repository created from template release v0.1.0
      When the owner runs onboarding in preview mode
      Then onboarding lists the 76 files it will delete and the files it will rewrite
      And no file in the repository changed

    @B-004-6
    Scenario: Template links and ids are replaced by the product's
      Given the owner answers name "invoice-hub", owner "acme" and issue key prefix "INV"
      When onboarding finishes
      Then no guide page, README or rules file links to the template's own repository
      And the guide links point to the repository "acme/invoice-hub"
      And the shared usage examples show "INV" as the issue key prefix
      And the repository records that it started from template release v0.1.0

    @B-004-7
    Scenario: A missing answer stops onboarding before any change
      Given the owner gives no product name
      When the owner runs onboarding
      Then onboarding stops with the message that the product name is required
      And no file in the repository changed

  Rule: Onboarding ends green, keeps the gates and never deletes the owner's work
    @B-004-8
    Scenario: The full check passes with a real eval set
      Given a new repository created from template release v0.1.0
      When an agent runs onboarding with name, owner, description and prefix given up front
      Then onboarding asks no question
      And the full check passes without any manual edit
      And the eval set has at least 2 questions for each shared package

    @B-004-9
    Scenario: A second run keeps the owner's work
      Given onboarding already ran
      And the owner then added the domain "billing" and the epic "EPIC-001"
      When the owner runs onboarding again
      Then onboarding reports that the repository is already onboarded
      And the domain "billing" and the epic "EPIC-001" still exist
      And no file changed

    @B-004-10
    Scenario: Onboarding refuses a repository with uncommitted changes
      Given a new repository with 1 uncommitted change
      When the owner runs onboarding
      Then onboarding stops with the message to commit or discard the change first
      And no file changed

Feature: Take template releases into a product repository

  Rule: An update proposes the latest release and changes only shared files
    @B-004-11
    Scenario: Pending releases become one proposal to the latest
      Given a product repository that records template release v0.1.0
      And the template published v0.2.0, which changes the lock check and adds the skill "release-notes"
      And the template published v0.3.0
      When the owner runs the update
      Then one proposal for v0.3.0 exists
      And it contains the changed lock check and the new skill "release-notes"
      And it contains the release notes of v0.2.0 and v0.3.0
      And it contains no epic, spec, plan or backlog file

    @B-004-12
    Scenario: Unreleased template work is not proposed
      Given the template has 5 commits after its latest release v0.2.0
      And the product repository records v0.2.0
      When the owner runs the update
      Then no proposal is created
      And the update reports that the repository is up to date with v0.2.0

    @B-004-13
    Scenario: A starter file the owner rewrote is not touched
      Given the owner rewrote the product description in the root rules file
      And template release v0.2.0 changes the template's own description
      When the owner runs the update
      Then the proposal does not change the owner's product description

  Rule: An update keeps local changes and shows what it cannot do
    @B-004-14
    Scenario: A local edit and a template change in the same shared file are combined
      Given the owner changed the fix-attempt limit to 3 in a shared skill
      And template release v0.2.0 adds a new step at the end of the same skill
      When the owner runs the update
      Then the proposal keeps the limit of 3
      And the proposal contains the new step

    @B-004-15
    Scenario: A starter file that needs a change is listed, not changed
      Given template release v0.2.0 adds the command "template-update"
      And its release notes say that the root rules file must mention it
      When the owner runs the update
      Then the proposal does not change the root rules file
      And the proposal lists the root rules file under "Needs manual change"

    @B-004-16
    Scenario: Conflicts are shown, not resolved
      Given the owner changed the fix-attempt limit to 3 in a shared skill
      And template release v0.2.0 changes the same limit to 4
      And template release v0.2.0 deletes a shared script that the owner changed
      When the owner runs the update
      Then the proposal marks a conflict on the limit line
      And the proposal keeps the changed script
      And the proposal lists both files first under "Conflicts"

    @B-004-17
    Scenario: A shared file deleted by the template is deleted if unchanged
      Given template release v0.2.0 deletes a shared script that the owner never changed
      When the owner runs the update
      Then the proposal deletes that script

  Rule: One open proposal at a time, inside the product's own gates
    @B-004-18
    Scenario: A newer release refreshes the open proposal
      Given an open proposal for v0.2.0
      And the template published v0.3.0
      When the owner runs the update
      Then the open proposal now targets v0.3.0
      And no second proposal exists

    @B-004-19
    Scenario: The proposal passes the product's traceability and changelog gates
      Given a product repository whose gates require a trace and a changelog line for every change
      When the owner runs the update for v0.2.0
      Then the proposal traces to template release v0.2.0
      And the proposal adds 1 changelog line for v0.2.0

    @B-004-20
    Scenario: The update never merges its own proposal
      Given an update proposal for v0.2.0 with a passing full check
      When the update finishes
      Then the proposal is open and not merged
      And auto-merge is off for the proposal
```

### 3.3 Product Owner decisions (2026-12-05)
| # | Question | Options | Recommended | Answer |
|---|---|---|---|---|
| Q1 | Do the decision records that explain the shared machinery (ADR 0001–0004) go to product repositories? | (a) Yes, as shared files, so updates refresh them. (b) No, they stay in the template and the guide links to them. (c) Only ADR 0001. | (b) — Product ADR numbers start clean, and the guide already links to the template. | (b) — ADRs stay in the template; the guide links to them. |
| Q2 | Who cuts template releases, and how often? | (a) The maintainer, at the end of each epic and at least every 30 days. (b) The maintainer, only when they decide. (c) A release on every merge to master. | (a) — A clear cadence keeps releases small; (c) makes every half-done change a release. | (a) — The maintainer releases at the end of each epic and at least every 30 days. |
| Q3 | Do you accept the 2-slice plan and its cut line (2.1)? | (a) Yes. (b) Slice 1 only in this epic; slice 2 becomes its own epic. | (a) — You need both, and the cut line protects the appetite. | (a) — 2 slices with the cut line in 2.1. |
| Q4 | Do you accept dropping the weekly schedule and the per-file opt-out list (2.5)? | (a) Yes, revisit after 3 adopters. (b) Keep the schedule. (c) Keep the opt-out list. | (a) — Built for 1 adopter, both are cost with no demand yet. | (a) — No schedule and no opt-out list; revisit after 3 adopters. |

## 4. Impact map
- **Domains likely affected:** the shared scripts and Makefile (new commands and 2 new checks), skills (a new onboarding skill; the release skill gets the green-template rule and the release notes that updates read), the human guide (the "new project" page becomes short), the 32 shared files that cite template history.
- **Other epics or teams affected:** the release process becomes a dependency of updates: no release, no update. EPIC-003 (nightly run) must not pick up update proposals as normal issues.

## 5. Definition of done
- [ ] Every scenario in section 3 passes as an automated test.
- [ ] Shared files cite no template history ids, and the check for it is part of the full check.
- [ ] The template has its first release before slice 2 starts.
- [ ] Onboarding time is measured on 1 real new product repository (metric 1 in 1.4).
- [ ] The "Use it for a new project" guide page describes the new flow, including how to record the version for older repositories.
- [ ] Spec `docs/specs/SPEC-004-*.md` is `tech_approved`.

## 6. Review findings (2026-12-05)
Panel: Contrarian (C), Premortem (P), Simplifier (S). 1 round. 15 findings merged into 12.

| id | severity | role | location | finding | suggestion | response |
|---|---|---|---|---|---|---|
| F1 | blocker | C, P | 1.6, 1.2 | The key assumption (clean shared/product split) was not checked before choosing a shape. | Run the classification count now. | accepted — counted: 72 history, 4 examples, ~150 shared, 17 mixed (1.2, 1.6). |
| F2 | blocker | P | 1.4, DoD | Updates depend on a release cadence that does not exist; releases may carry half-done work. | Make releases gated; name owner and cadence; add a freshness metric. | accepted — rule 2 + B-004-2, freshness metric, first release a precondition for slice 2, Q2 for owner and cadence. |
| F3 | major | C, P, S | 2.1, 2.3 | "6–9 sessions" is unsupported for everything bundled; no cut line. | Split into slices; name what is cut first. | accepted — 2 slices of max 5 sessions, cut line in 2.1, Q3. |
| F4 | major | C, P | 2.4, 1.9 | Removing template history ids from 32 shared files is a hidden prerequisite. | Make it an explicit deliverable with a check. | accepted — rule 3, B-004-3, DoD item. |
| F5 | major | C | B-004-8, rule 3 | Rerun safety undefined; mass deletion with no preview; no refusal on a dirty repository. | Add preview, rerun-with-owner-work and dirty-repo scenarios. | accepted — B-004-5, B-004-9, B-004-10. |
| F6 | major | P | B-004-6, 2.4 | A green check after onboarding may be green only because evals were emptied. | Lock the starting eval set as a behavior. | accepted — B-004-8 requires min 2 questions per shared package. |
| F7 | major | P | B-004-13..15 | A shared change can need a starter-file change; shared-only updates break silently. | Add a "Needs manual change" behavior. | accepted — B-004-15. |
| F8 | major | C, P, S | Q2, B-004-12, metric 3 | Weekly schedule adds cost for 1–3 repos; stale proposals pile up; "reached" is not "taken"; B-004-12 is not testable. | On demand only; one open proposal; "taken" = merged or declined; testable no-merge scenario. | accepted — schedule is a no-go, B-004-18, metric 3 rewritten, B-004-20 replaces old B-004-12. |
| F9 | major | C | 4 | Proposals must pass the product's traceability and CHANGELOG rules. | Add a behavior. | accepted — B-004-19. |
| F10 | major | S | old B-004-18..20, rule 6 | Opt-out list, legacy-version prompt and delete-of-changed-file case serve rare cases. | Cut opt-out and legacy prompt; fold delete-of-changed into conflicts. | accepted — opt-out is a no-go, legacy is a guide step, B-004-16 covers it. |
| F11 | major | C, P | 2.3 | Shape B and a merge of tagged releases were dismissed without a look. | Time-boxed comparison of engines. | accepted — rabbit hole 1: 2-hour spike in the spec; Shape B's engine stays a candidate inside A. |
| F12 | minor | S | old B-004-7, 10, 16, 21; Q3; Q4 | Redundant scenarios and a non-question; label creation is a code-host integration for a one-off step. | Fold scenarios; drop label creation. | accepted — 22 → 20 scenarios; onboarding prints host steps (2.5). |

## 7. Product Owner gate
_Only a human moves `product_grilling` → `product_approved`._
- [x] Problem and cost of doing nothing are clear.
- [x] Appetite set; chosen shape fits it.
- [x] No-gos and rabbit holes listed.
- [x] Behaviors locked; no open questions.
- [x] Review blockers resolved or accepted in writing.

## Run journal
- 2026-12-05T11:54Z · product-pipeline · intake · Tier medium (2 capabilities, several valid solutions, touches scripts, skills, CI and guide). Epic created. · next: discovery
- 2026-12-05T11:54Z · discovery · brief · Brief written from repository facts. Owner asked earlier whether template history goes to product repositories; answered in 1.9. · next: shape
- 2026-12-05T11:54Z · shape · shapes · 2 shapes; A recommended; appetite small_batch proposed. The owner asked for a full draft to review in one pass, so shape and appetite choices are recommendations pending the Product Owner. · next: behaviors
- 2026-12-05T11:54Z · behaviors · example map + Gherkin · 8 rules, 22 scenarios. Not locked. 4 open questions for the Product Owner. · next: review-panel (mode product, 3 roles)
- 2026-12-05T12:20Z · review-panel · round 1 · Contrarian, Premortem, Simplifier in parallel; 2 blockers, 9 major, 1 minor after merge; all accepted and applied. Classification count run (1.2). Now 8 rules, 20 scenarios (B-004-1..20), 4 open questions (Q1–Q4). Status set to product_grilling. · next: Product Owner answers Q1–Q4, picks the shape, locks behaviors, then sets product_approved
- 2026-12-05T12:45Z · product-pipeline · PO decisions · Matheus answered Q1 (b), Q2 (a), Q3 (a), Q4 (a) and chose Shape A. Behaviors not locked yet; status stays product_grilling. · next: PO locks behaviors and sets product_approved; then a new session runs tech-design
- 2026-12-05T13:00Z · product-pipeline · PO gate · Matheus approved in chat; behaviors locked; status set to product_approved. · next: tech-design
- 2026-12-05T13:40Z · tech-design · spec · SPEC-004 written (6 slices, ADR 0005 and 0006 Proposed), tech review panel run, status tech_grilling. · next: architect gate on SPEC-004
- 2026-12-05T14:10Z · tech-design · issues · SPEC-004 tech_approved; issues AIF-37 … AIF-42 (#65–#70) created. · next: human adds `ready`; status moves to in_execution when work starts
