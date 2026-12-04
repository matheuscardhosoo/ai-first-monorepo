# SDLC reference

Detail moved out of the root `AGENTS.md` to keep it small. Root rules stay in `AGENTS.md`.

## 1. Dual-Grilling SDLC State Machine

Two grilling and approval moments happen before any code is written:

```mermaid
flowchart TD
    subgraph Phase1["Moment 1: Business Definition"]
        A["Feature / Problem Request"] --> B["Skill 01: Business Discovery"]
        B --> C["Socratic Product Grilling<br/>(Zero Tech Details Allowed)"]
        C --> D["Output: docs/epics/EPIC-*.md<br/>status: product_grilling"]
        D --> E{"Human PO Approval Gate"}
        E -->|Approved| F["status: product_approved"]
        E -->|Feedback| B
    end

    subgraph Phase2["Moment 2: Technical Definition"]
        F --> G["Skill 02: Technical Design"]
        G --> H["Architecture Grilling<br/>(Failure Modes, Scale, Security)"]
        H --> I["Output: docs/specs/SPEC-*.md<br/>status: tech_grilling"]
        I --> J{"Human Lead Architect Gate"}
        J -->|Approved| K["status: tech_approved"]
        J -->|Feedback| G
    end

    subgraph Phase3["Moment 3: Implementation & Validation"]
        K --> L["Skill 03: Dev Execution<br/>(Acquires docs/plans/ file locks)"]
        L --> M["Skill 04: Test Validation<br/>(TDD Red-Green & Edge Cases)"]
        M --> N["Skill 05: Code Review & Governance<br/>(Dual Intent & Tech Audit)"]
        N -->|Approved| O["Release / Merge & Release Locks"]
    end

    subgraph ClosedLoop["Incident & Continuous Learning"]
        O -.->|Production/CI Bug| P["Skill 06: Maintenance & RCA<br/>(docs/knowledge/ update)"]
        O -.->|Periodic Audit| Q["Skill 07: Continuous Evaluator<br/>(Tech Debt to Epic)"]
        P -.-> Phase1
        Q -.-> Phase1
    end
```

## 2. Agent Skills

Skills live in `.ai/skills/<name>/SKILL.md`. Read `.ai/skills/CONVENTIONS.md` once per session (and `.ai/skills/GITHUB.md` before any GitHub action).

**Entry points**

| Skill | Use when |
| :--- | :--- |
| `product-pipeline` | A new idea or problem → approved Epic (runs `discovery`, `shape`, `behaviors`, `review-panel`) |
| `tech-design` | An approved Epic → Spec, ADRs and vertical slices → issues |
| `write-issue` | A slice, bug or small request → an agent-executable GitHub issue |
| `implement-issue` | An issue link or number → a verified PR |
| `debug-rca` | A bug, an incident or red CI |
| `review-pr` | Review a PR or a diff (escalates to `review-panel`) |
| `tech-debt-audit` | A periodic health check of one domain |
| `triage-issues` | Groom the backlog; propose which issues get `ready` and in what order |
| `pr-lifecycle` | Open a PR, fix red CI, answer review comments, hand the merge to a human |
| `git-workflow` | Branch, commit, rebase, resolve conflicts, push safely |
| `release` | Draft release notes, CHANGELOG and a draft GitHub release |

**SDLC phases**

| Phase | Skill(s) | Mandatory output | Gate |
| :--- | :--- | :--- | :--- |
| **01. Discovery** | `product-pipeline` → `discovery`, `shape`, `behaviors` | `docs/epics/EPIC-[id]-[slug].md` | `product_approved` (human) |
| **02. Architecture** | `tech-design` | `docs/specs/SPEC-[id]-[slug].md`, ADRs, issues | `tech_approved` (human) |
| **03. Execution** | `implement-issue` | `docs/plans/PLAN-[id]-01.md` + PR | `ready` label; `make check-locks` passes |
| **04. Testing** | `test-validation` | One test per behavior (`@B-...`) | `make test` passes |
| **05. Governance** | `review-pr` (+ `review-panel`) | PR review | Human merge; locks released |
| **06. Maintenance** | `debug-rca` | `docs/rca/INC-[id].md` + lesson | Reproduction test first |
| **07. Evaluation** | `tech-debt-audit` | `docs/evals/EVAL-[date]-[domain].md` | Human approval |

`architecture-standards` applies in every phase.

## 3. Multi-Agent Concurrency & File Lock Engine

Before modifying or creating any code in `apps/` or `packages/`:

1. **Verify Approvals:** Confirm the GitHub issue has the `ready` label, or the Epic is `product_approved` and the Spec is `tech_approved`.
2. **Register Plan:** Create `docs/plans/PLAN-[epic_id]-[seq].md` with:
   - `status: in_progress`
   - Explicit list of `locked_files`
3. **Audit Conflicts:** Run the lock validator:
   ```bash
   make check-locks
   ```
4. **Collision Rule:** If `make check-locks` reports that a file you need is locked by another in-progress plan, **HALT IMMEDIATELY**. Request human intervention. Never overwrite files locked by a parallel agent.
5. **Release Locks:** Upon completion or rollback, set plan status to `completed` or `failed` so other agents can proceed.
