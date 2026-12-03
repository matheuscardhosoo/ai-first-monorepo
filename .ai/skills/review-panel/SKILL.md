---
name: review-panel
description: Runs an adversarial review of an epic, spec, plan or PR with fixed reviewer roles (steelman, contrarian, premortem, user advocate, security, simplifier), in parallel sub-agents when available, then merges findings by severity. Use before a human gate, or when asked to challenge, stress-test, red-team, premortem or "poke holes in" a document or change.
---

# Review panel (adversarial review)

Sources: Du et al., "Improving Factuality and Reasoning in Language Models through Multiagent Debate" (2023, arXiv 2305.14325); Edward de Bono, *Six Thinking Hats* (1985); Gary Klein, "Performing a Project Premortem" (HBR, 2007); steelman / devil's advocate practice; Anthropic, "Building effective agents" (evaluator-optimizer pattern).

Read `.ai/skills/CONVENTIONS.md` first. The panel **proposes findings**. It never approves and never edits the artifact.

## Inputs
- `target`: path of the artifact (epic, spec, plan) or a PR number.
- `mode`: `product` (epic), `tech` (spec/plan), or `code` (PR).
- `rounds`: 1 (medium tier) or 2 (complex tier). Default 1.

## Roles
| Role | Fixed point of view (one hat each) | Asks |
|---|---|---|
| **Steelman** | Strongest version of the proposal | "What is the best argument for this? What would make it clearly right?" |
| **Contrarian** | Devil's advocate | "What is the strongest case that this is the wrong thing, or the wrong way?" |
| **Premortem** | It is 6 months later and this failed | "Write the 3 most likely stories of how it failed." |
| **User advocate** | The primary user | "Where does the user get stuck, confused or hurt?" |
| **Security & safety** | Attacker and auditor | "What can be abused, leaked, injected or lost?" (include LLM01 prompt injection and the "lethal trifecta": private data + untrusted input + a way to send data out) |
| **Simplifier** | Appetite guard | "What can we cut and still solve the problem? What is gold-plating?" |

Medium tier: Contrarian, Premortem, Simplifier. Complex tier: all 6.
Mode `code`: replace User advocate with **Test skeptic** ("Which behavior has no test that would fail if the code broke?").

## Steps
1. **Prepare one brief** (max 30 lines) for all reviewers: the artifact path, the mode, the tier, and the acceptance bar ("would a careful senior reviewer block this?"). Reviewers read only the artifact and the files it links. Nothing else.
2. **Run the roles.**
   - If you can start sub-agents (for example the Task/Agent tool), start one per role **in parallel**. Give each the brief and its role row only. Use the small or mid model tier.
   - If you cannot, run the roles one after another yourself. Before each role, re-read only the role row. Do not let one role see another role's output in round 1.
3. **Each role returns max 5 findings** in this format:
   `- [severity: blocker|major|minor] <location> — <finding> — <suggested change>`
4. **Round 2 (complex tier only).** Give every role the merged round-1 list. Each role may: agree, disagree with a reason, or add max 2 new findings. This is the debate step.
5. **Merge.** Remove duplicates. Keep the highest severity. Sort blocker → minor. Drop findings that only restate taste ("I prefer…").
6. **Write the result** into the artifact under `## Review findings (<date>)` as a table: id, severity, role, location, finding, suggestion, `response` (empty). Append a journal entry.
7. **Report** to the human: counts by severity and the blockers in full.

## Author response
The author (or the agent that owns the artifact) fills `response` for each finding: `accepted — <change>`, `rejected — <reason>`, or `deferred — <issue link>`. A human must accept every `rejected` blocker in writing before the gate.

## Budget
Max 2 rounds. Max 6 roles. Max 30 findings after merge.
