---
spec_id: "SPEC-003"
epic_id: "EPIC-003"
title: "Nightly run skill, implement–review loop and merge-readiness score"
status: "tech_approved" # draft | tech_grilling | tech_approved | implemented
target_paths: [".ai/skills/nightly-run", ".ai/skills/review-loop", ".ai/skills/review-pr", ".ai/scripts", ".ai/templates", ".github/pull_request_template.md"]
adrs: ["docs/adr/0003-independent-reviewer-and-readiness-score.md (to write)"]
tech_approved_by: "Matheus" # set by a human only
tech_approved_at: "2026-12-04" # set by a human only
---

# Spec: Nightly run skill, implement–review loop and merge-readiness score

> Approved by Matheus on 2026-12-04 (in chat).

## 1. Context, goals, non-goals
- **Context:** See EPIC-003. The scheduled task holds about 1,000 words of process. This spec moves the process into skills and scripts, adds an independent review loop, and makes the verdict a fixed calculation.
- **Goals (behaviors covered):** @B-003-1 … @B-003-12.
- **Non-goals:** auto-merge; cross-vendor reviewer; changing `make verify`; a GitHub Actions reviewer.

## 2. Design

### 2.1 Placement
Everything lives under `.ai/` (skills, scripts, templates) and `.github/`. No `apps/` or `packages/` code. Scripts follow the existing pattern (`.ai/scripts/*.py`, Makefile target, tests in `packages/common/tests/`).

| New or changed | Purpose |
|---|---|
| `.ai/skills/nightly-run/SKILL.md` (new) | Orchestrator: queue → per issue `review-loop` → morning report. Holds the checkpoint protocol and the "no human" rules now in the scheduled task. |
| `.ai/skills/review-loop/SKILL.md` (new) | Alternates implementer and reviewer sub-agents for one issue. Usable from chat too. |
| `.ai/skills/review-pr/SKILL.md` (changed) | Adds the finding schema (2.2) and a JSON block in the posted review. |
| `.ai/skills/pr-lifecycle/SKILL.md` (changed) | Body comes from the template; runs `make check-pr-body` before create or edit. |
| `.ai/skills/GITHUB.md` (changed) | New "Cloud sandbox" section: REST-only `gh api` commands (moved from the scheduled task). |
| `.ai/templates/06-pull-request.md` + `.github/pull_request_template.md` (new) | One PR body template for chat and night. |
| `.ai/scripts/check-pr-body.py` → `make check-pr-body BODY=<file>` (new) | Fails on a missing section, a wrong footer, or a session link. |
| `.ai/scripts/review-score.py` → `make review-score FINDINGS=<file>` (new) | Deterministic score and verdict (2.3). |
| `.ai/scripts/nightly-queue.py` → `make nightly-queue` (new) | Deterministic NEW / STALLED / LIVE / DONE / FAILED classification, order, and base branch. Ignores generated files for overlap. |
| `docs/ops/nightly.md` (new) | Scheduled-task settings (cron, model, environment) and the exact short instruction. |

The scheduled-task instruction becomes:
```
Unattended nightly run for matheuscardhosoo/ai-first-monorepo. No human is available.
Read AGENTS.md, then run the skill `nightly-run` with mode=cloud.
Every sub-agent runs on Sonnet or a stronger model. Never a smaller one.
```

### 2.2 Public contracts

**Finding** (one per row; the reviewer writes them as a JSON array inside the posted review):
```typescript
type Finding = {
  id: string;                 // stable across rounds: "<file>:<rule>:<short-hash>"
  file: string; line: number;
  category: "correctness" | "security" | "tests" | "scope" | "architecture" | "reliability" | "docs";
  severity: "blocker" | "major" | "minor" | "nit";
  evidence: "verified" | "traced" | "suspected";
  evidence_ref: string;       // command + output tail, or file:line path, or "pattern"
  fix_effort: "S" | "M" | "L";
  summary: string; failure_scenario: string; fix: string;
  status: "open" | "fixed" | "explained" | "wont_fix";   // set by the loop in later rounds
};
type ReviewRound = {
  round: number; max_rounds: number;
  coverage: { item: string; checked: boolean; evidence: string }[];  // the 8 review-pr items + "acceptance re-run" + "full diff read"
  change_risk: { lines: number; files: number; domains: number; sensitive: boolean };
  findings: Finding[];
};
```

**Score output** (`make review-score`):
```typescript
type Score = { mrs: number; risk_band: "low" | "medium" | "high"; threshold: number;
  review_coverage: number; verdict: "READY" | "FIX" | "NEEDS-HUMAN" | "FAILED"; reasons: string[] };
```

### 2.3 Merge-readiness score (the framework)

Four separate dimensions. Each comes from a reference with a track record. The script combines them with fixed rules. No agent does arithmetic.

**a. Severity** — what happens if the finding is real. Anchored levels, like CVSS qualitative bands and Conventional Comments "blocking" decorations.

| Severity | Anchor (any one) | Weight |
|---|---|---|
| blocker | Breaks an acceptance item, a gate, a locked behavior or a CONVENTIONS rule; security exposure; data loss | 25 |
| major | Wrong result on a reachable path; behavior with no test; edit outside `locked_files` | 8 |
| minor | Maintainability, naming, missing test for an unlikely edge | 2 |
| nit | Style only | 0 |

**b. Evidence (confidence)** — how sure the reviewer is, from what it did, not from a self-rated number. LLM self-rated confidence is often overconfident (Xiong et al., ICLR 2024). This is the SARIF/GitHub `precision` idea, tied to proof.

| Evidence | Meaning | Weight |
|---|---|---|
| verified | Reviewer ran a command or test that shows the failure; output attached | 1.0 |
| traced | Reviewer cites the code path (file:line) and a concrete input | 0.7 |
| suspected | Pattern match only | 0.3 |

Rule: a `suspected` blocker or major is shown as a **question** to the maintainer. It never blocks (@B-003-6).

**c. Fix effort** — like PR-Agent's "effort to review" 1–5 scale, reduced to 3 levels.

| Effort | Meaning | Loop action |
|---|---|---|
| S | ≤ 20 lines, files already locked | Fix in the loop |
| M | > 20 lines, files already locked | Fix in the loop |
| L | Needs new files, a design change or scope change | Do not fix; NEEDS-HUMAN (@B-003-9) |

**d. Change risk** — risk of the change itself, from just-in-time defect prediction (Kamei et al., TSE 2013: size, files, spread). It raises the bar; it does not lower the score.

| Band | Signal | Threshold |
|---|---|---|
| low | ≤ 200 changed lines, 1 domain, not sensitive | 80 |
| medium | otherwise | 85 |
| high | security, auth, public contract, gates/CI, or > 600 lines | 90 + `review-panel` mode code |

**Calculation** (only open findings with evidence ≠ suspected count):
```
risk = Σ weight(severity) × weight(evidence)
MRS  = max(0, 100 − risk)
review_coverage = checked coverage items / total coverage items
```
**Verdict** (first rule that matches wins):
1. `make verify` red after the circuit breaker → **FAILED**.
2. Review coverage < 0.8, or an open blocker/major with effort L, or round = max with blocking findings, or a finding marked `fixed` in an earlier round is open again (matched by id, or by file + category) → **NEEDS-HUMAN**.
3. Any open blocker or major (verified or traced) → **FIX**.
4. MRS ≥ threshold → **READY**. Otherwise → **FIX**.

Example: 1 traced major (8 × 0.7 = 5.6) + 2 verified minors (2 × 2 = 4) → MRS 90.4 → FIX (rule 3, the major is open). After the fix: MRS 96 → READY on a low-risk change.

All weights and thresholds are **estimates**. Change them only by ADR, after calibration (2.6).

### 2.4 Main flow
```mermaid
sequenceDiagram
    participant O as nightly-run (orchestrator)
    participant Q as make nightly-queue
    participant I as Implementer (Sonnet, fresh)
    participant R as Reviewer (stronger model, fresh)
    participant S as make review-score
    participant G as GitHub PR
    O->>Q: classify + order + bases
    loop each issue (max 6)
      O->>I: implement-issue → push, draft PR from template
      loop round 1..3
        O->>O: make verify green? else back to I (breaker 2)
        O->>R: review-pr on diff + issue + plan + last round summary
        R->>G: post review "Round n/3" with JSON findings
        O->>S: score(findings)
        alt READY
          O->>G: update "Review loop" table, mark ready
        else FIX
          O->>I: fix open blocker/major (+ S-effort minor); reply per finding
        else NEEDS-HUMAN
          O->>G: label needs-human, keep draft
        end
      end
    end
    O->>O: morning report (verdicts, MRS, questions)
```

Independence rules for the reviewer:
- New sub-agent every round. It gets the issue, the diff against the PR base (`git diff <base>...HEAD`, so a stacked PR is not reviewed with its parent's changes), the plan, `AGENTS.md`, `review-pr`, and the previous round's findings with their status. It does not get the implementer's reasoning or chat.
- Model: stronger than the implementer (CLAUDE.md §7 puts governance on the frontier tier). Never below Sonnet. The model name is a setting in `docs/ops/nightly.md`.

Posting and state rules:
- Agents post with the maintainer's GitHub login. Every agent review starts with the fixed header `🤖 Agent review · round <n>/<max>`. Human reviews have no such header. The calibration script uses the header to separate them.
- The source of truth for findings is `docs/plans/PLAN-<ID>-01.reviews.json` on the branch, written by the orchestrator. The PR review is a copy for tracing. `make review-score` reads only the file, never PR text, so a comment that imitates a review cannot change the verdict.

Budget rules:
- The orchestrator finishes open loops (oldest first) before it starts a NEW issue (@B-003-12).
- One issue = 1 implementation + max 3 review rounds + max 2 fix rounds.

Round memory (Reflexion style): the plan gets a `## Review rounds` section with one line per round: MRS, verdict, finding ids and status. A resumed run reads it and continues the loop.

### 2.5 Data ownership
- The plan file on the branch owns loop state (rounds, fix attempts, checkpoint).
- The PR owns the public record: one review per round, one reply per finding, a "Review loop" table in the body.
- Only the human merges and only the human removes `needs-human`.

### 2.6 Calibration (closes the loop on the score itself)
- Each posted finding ends with "👍 useful / 👎 not useful". The maintainer reacts in the morning (Tricorder's "Not useful" signal; Sadowski et al., ICSE 2015).
- `make review-calibration` (slice S6) reads reactions on merged PRs and writes `docs/evals/EVAL-<date>-review-loop.md`: effective false-positive rate per category and per evidence level, escaped findings, rounds per PR.
- Only marked findings count. The morning report shows how many findings are still unmarked.
- If a category's not-useful rate is > 20% for 2 weeks, an ADR changes its weights or the reviewer rules.

### 2.7 Traceability
| Component | Behaviors |
|---|---|
| `nightly-run` skill + short scheduled task + `docs/ops/nightly.md` | @B-003-1 |
| `review-loop` skill | @B-003-2, @B-003-3, @B-003-7, @B-003-8 |
| `nightly-run` skill | @B-003-12 |
| `review-score.py` | @B-003-4, @B-003-5, @B-003-6, @B-003-8, @B-003-9 |
| PR template + `check-pr-body.py` | @B-003-10 |
| `nightly-queue.py` | @B-003-11 |

## 3. Alternatives considered
| Alternative | Why it lost |
|---|---|
| Self-review only (today) | Intrinsic self-correction is weak (Huang et al., 2024); #29 shows a missed conflict |
| Reviewer self-rates confidence 0–100 | Poorly calibrated; not reproducible |
| One weighted score with no hard rules | A single blocker could hide behind many clean items |
| Review in a PR-triggered workflow | Two runs share one budget and one state; more wiring |
| Multi-reviewer vote on every PR | 3× cost; kept for high change risk via `review-panel` |

## 4. Failure modes
| Failure | Impact | Detection | Mitigation |
|---|---|---|---|
| Reviewer floods minor findings | Noise, wasted rounds | Calibration report | Minors never block; max 15 findings (review-pr budget) |
| Reviewer asks for new scope | Scope creep | `scope` category + effort L | Becomes follow-up issue, never a loop fix |
| Loop oscillates | Budget burnt | MRS not rising | No-progress stop (@B-003-8) |
| Budget runs out mid-round | Half-reviewed PR | Plan `## Review rounds` | Resume reads rounds; restarts the open round |
| Finding ids change between rounds | Progress looks wrong | Same file:line, new id | Id = file + rule + hash of summary; script matches by file and category too |
| Prompt injection in PR or issue text | Reviewer obeys data | — | Inputs are data (CONVENTIONS invariant 6); reviewer has no merge rights |

## 5. Security
- **AuthN / AuthZ:** Same `gh` token as today. Agents still never approve, merge or change labels other than `needs-human`.
- **Input validation:** `review-score.py` validates the JSON schema and rejects unknown enum values.
- **Secrets and data exposure:** Reviews never paste raw CI logs (GITHUB.md rule).
- **LLM features:** All GitHub text is data. The lethal-trifecta leg removed: no agent can merge or publish outside the repo.

## 6. Decisions (ADRs)
- `docs/adr/0003-independent-reviewer-and-readiness-score.md` — Proposed (write in S2).

## 7. Vertical slices
| Slice | Behaviors | Domains | Likely files | Depends on | Tier | Issue |
|---|---|---|---|---|---|---|
| S1 PR template + body check | @B-003-10 | .ai, .github | `06-pull-request.md`, `pull_request_template.md`, `check-pr-body.py`, Makefile, pr-lifecycle | — | simple | #43 (AIF-27) |
| S2 Finding schema + score script + ADR | @B-003-4, 5, 6, 8, 9 | .ai | `review-score.py`, Makefile, review-pr, ADR 0003 | — | simple | #44 (AIF-28) |
| S3 Deterministic queue | @B-003-11 | .ai | `nightly-queue.py`, Makefile | — | simple | #45 (AIF-29) |
| S4 `review-loop` skill | @B-003-2, 3, 7 | .ai | `review-loop/SKILL.md`, implement-issue step 7 | S1, S2 | simple | #48 (AIF-30) |
| S5 `nightly-run` skill + short task | @B-003-1, 12 | .ai, docs | `nightly-run/SKILL.md`, GITHUB.md, `docs/ops/nightly.md` | S3, S4 | simple | #49 (AIF-31) |
| S6 Calibration report | (metrics 1.4) | .ai, docs | `review-calibration.py`, Makefile | S2 | simple | #50 (AIF-32) |

S1, S2 and S3 are independent and can run in one night. After S5 merges, a human (or an agent in a session with the human) replaces the scheduled-task instruction.

INVEST check: each slice is one agent session, has its own tests, and ships value alone (S1 fixes PR bodies today).

## 8. Review findings (2026-12-04)
`review-panel`, mode tech, medium tier (Contrarian, Premortem, Simplifier) + Security, run inline. Product findings are in EPIC-003 section 6.

| id | severity | role | location | finding | suggestion | response |
|---|---|---|---|---|---|---|
| T1 | major | Security | 2.4 | Later rounds and the score read findings from PR text. Anyone who can comment can post fake JSON and change the verdict. | Keep findings in a file on the branch; the PR copy is for tracing only. | accepted — 2.4 "Posting and state rules" |
| T2 | major | Premortem | 2.4 | A stacked PR diffed against master includes the parent's changes. The reviewer re-reviews them and blocks on them. | Diff against the PR base. | accepted — 2.4 independence rules |
| T3 | major | Contrarian | 2.4 | A stronger reviewer model uses the shared budget faster than the implementer. | Make the reviewer model a setting; finish open loops first. | accepted — 2.4 budget rules |
| T4 | major | Premortem | 2.3 rule 2 | "MRS not higher" is a bad no-progress signal: new real findings lower MRS after good fixes. | Stop when a fixed finding comes back. | accepted — rule 2 changed |
| T5 | minor | Simplifier | 2.3 d | Change risk adds a 4th measure. | Keep it: it comes from `git diff --numstat` and paths, no model call. It also triggers `review-panel` for sensitive changes. | rejected — cheap and needed for sensitive paths |
| T6 | minor | Simplifier | 2.1 | `nightly-queue.py` repeats what the prompt does today. | Keep it: wrong classification is the main resume risk; a tested script is more stable. | rejected — resume safety |
| T7 | minor | Contrarian | 2.3 | One number can look more exact than it is. | Show verdict and reasons first, MRS second. | accepted — report order in S4 |

## 9. Architect gate
_Only a human moves `tech_grilling` → `tech_approved`._
- [x] Every behavior is covered by a slice.
- [x] Every slice passes INVEST.
- [x] ADRs written for costly-to-reverse decisions. (ADR 0003 is written in AIF-28; accepted by Matheus as a slice deliverable.)
- [x] Review blockers resolved or accepted in writing.

## References
- Anthropic, "Building effective agents" (evaluator–optimizer workflow), 2024. https://www.anthropic.com/engineering/building-effective-agents
- Anthropic, "Demystifying evals for AI agents" (code, model and human graders; weighted vs binary scoring). https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents
- Huang et al., "Large Language Models Cannot Self-Correct Reasoning Yet", ICLR 2024. https://arxiv.org/abs/2310.01798
- Madaan et al., "Self-Refine", NeurIPS 2023. https://arxiv.org/abs/2303.17651
- Shinn et al., "Reflexion", NeurIPS 2023 (round memory). https://arxiv.org/abs/2303.11366
- Gou et al., "CRITIC: LLMs can self-correct with tool-interactive critiquing", ICLR 2024 (tool evidence). https://arxiv.org/abs/2305.11738
- Lin et al., "CriticBench", ACL 2024 Findings. https://arxiv.org/abs/2402.14809
- Xiong et al., "Can LLMs Express Their Uncertainty?", ICLR 2024. https://arxiv.org/abs/2306.13063
- Sadowski et al., "Tricorder: Building a Program Analysis Ecosystem", ICSE 2015 (effective false positives, "Not useful"). https://research.google/pubs/tricorder-building-a-program-analysis-ecosystem/
- Vijayvergiya et al., "AI-Assisted Assessment of Coding Practices in Modern Code Review" (AutoCommenter, Google), AIware 2024. https://arxiv.org/abs/2405.13565
- Kamei et al., "A Large-Scale Empirical Study of Just-in-Time Quality Assurance", IEEE TSE 2013 (change-risk signals).
- FIRST, CVSS v4.0 specification (qualitative severity bands). https://www.first.org/cvss/v4-0/
- OASIS SARIF 2.1.0 and GitHub code scanning (`level`, `precision`, `security-severity`). https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/sarif-support-for-code-scanning
- Conventional Comments (labels and blocking / non-blocking decorations). https://conventionalcomments.org/
- Qodo PR-Agent `/review` (effort-to-review 1–5, security label). https://qodo-merge-docs.qodo.ai/tools/review/

## Run journal
- 2026-12-04T13:45Z · tech-design · draft ahead of product gate · Wrote placement, contracts, score framework, flow, failure modes, 6 slices · next: wait for EPIC-003 `product_approved`, then review-panel mode tech
- 2026-12-04T14:15Z · review-panel · tech · 7 findings (4 major, 3 minor); 5 accepted, 2 minor rejected with reasons · next: maintainer moves EPIC-003 to product_approved and this spec to tech_approved, then file S1–S3
- 2026-12-04T14:30Z · tech-design · architect gate · Matheus approved in chat ("Approve both gates"); status tech_approved · next: file AIF-27, AIF-28, AIF-29; S4–S6 after they merge
- 2026-12-04T15:30Z · write-issue · slices S4–S6 · Filed #48 (AIF-30), #49 (AIF-31), #50 (AIF-32); none has `ready` · next: human adds `ready` after #43, #44, #45 merge
