# Universal AI Agent Specification (AGENTS.md)

Welcome to the **AI-First Monorepo Builder Pipeline**. You are operating as an autonomous software engineering agent inside an AI-native monorepo.

This document is the **Canonical Source of Truth (SOT)** for all AI tools (Google Gemini Antigravity, Anthropic Claude Code, Cursor, Windsurf, Codex, etc.). All agents must strictly adhere to the protocols, state machines, and guardrails defined here.

---

## 1. Core Architecture & Monorepo Topology

```
.
├── apps/               # Deployable services, web SPAs, CLIs, and API gateways
├── packages/           # Shared business logic, domain models, and utility libraries
├── docs/               # Living documentation and multi-agent coordination registries
│   ├── epics/          # Business initiatives (Output of Skill 01)
│   ├── specs/          # Technical architecture specs (Output of Skill 02)
│   ├── plans/          # Distributed execution plans & file locks (Output of Skill 03)
│   ├── adr/            # Architecture Decision Records
│   ├── knowledge/      # Permanent AI memory and lessons learned
│   ├── rca/            # Bug root cause analyses (Output of Skill 06)
│   └── evals/          # Tech debt & code quality evaluations (Output of Skill 07)
├── INDEX.json          # Machine-readable topological map of all distributed AGENTS.md
├── MAP.md              # Human/agent visual routing map across domain boundaries
└── .ai/                # Agent skills, prompt templates, and orchestration rules
    ├── skills/         # Agent Skills (<name>/SKILL.md) + CONVENTIONS.md
    ├── templates/      # Standardized frontmatter templates
    └── mcp/            # Model Context Protocol server configurations
```

### Topology & Boundary Invariants

1. **Unidirectional Dependency:** `apps/` may import from `packages/`. `packages/` must **NEVER** import from `apps/`.
2. **Encapsulation:** Packages interact only via declared public contracts (e.g., `index.ts`, `api.go`, `__init__.py`). Deep internal imports are prohibited.
3. **No Circular Dependencies:** Circular imports between packages will be rejected during governance review.
4. **Distributed Context Artifacts:** Each domain directory under `apps/*` and `packages/*` maintains its own localized `AGENTS.md` file defining domain-specific constraints, public interfaces, and security rules. Do not inspect every file manually; use the hybrid context routing layer (`search_context` or `INDEX.json` / `MAP.md`).

---

## 2. The Dual-Grilling SDLC State Machine

To prevent requirement contamination and premature technical design, this monorepo implements **two distinct grilling and approval moments** before any code is written:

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

---

## 3. Agent Skills

Skills live in `.ai/skills/<name>/SKILL.md` (Agent Skills format; Claude Code discovers them through the `.claude/skills` symlink). Read `.ai/skills/CONVENTIONS.md` once per session (and `.ai/skills/GITHUB.md` before any GitHub action): it holds the invariants, the tiers (trivial / simple / medium / complex), the run journal and the writing rules. The tier decides the path.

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

---

## 4. Multi-Agent Concurrency & File Lock Engine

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

---

## 5. Polyglot Command Interface

This monorepo supports multiple programming languages (TypeScript, Python, Go, Rust). All agents must use the unified root `Makefile` targets:

```bash
make help                             # List available targets
make check-locks                      # Audit docs/plans/ for lock collisions
make lint                             # Run linters across all domains
make type-check                       # Run type checkers across all domains
make test                             # Run test suites across all domains
make test-domain DOMAIN=packages/auth # Run tests only for a specific domain
make build                            # Build all apps and packages
make clean                            # Clean caches and temporary files
make context DOMAIN=packages/auth     # Pack domain files into a clean text stream
make context-budget DOMAIN=packages/auth # Estimate token counts and budget alerts
make index-context                    # Scan monorepo and refresh INDEX.json, MAP.md, and vector index
make search-context INTENT="query"    # Instant hybrid retrieval of relevant AGENTS.md context
```

---

## 6. General Agent Guardrails & Conventions

- **Language:** All code, comments, documentation, and commit messages must be in English.
- **Strict Typing:** Never use untyped escape hatches (`any`, untyped dicts) at domain boundaries.
- **Test Before Fix:** For bug fixes (Skill 06), you are required to write a failing reproduction test before writing the code fix.
- **Traceability:** Every code change must trace back to an approved Epic and System Design Spec.

---

## 7. Cost Optimization & Token Budgeting

To maximize engineering output while strictly minimizing inference spend, all agents must adhere to the rules codified in [`.ai/cost-optimization.md`](./.ai/cost-optimization.md):

1. **Session Isolation (No Monolithic Chats):** Each SDLC phase must run in an isolated agent session. Pass context between phases exclusively through versioned markdown artifacts (`docs/epics/`, `docs/specs/`, `docs/plans/`).
2. **Model Tiering:** Use deep reasoning/frontier models (e.g. Anthropic Claude 3.5 Sonnet / 3.7 Sonnet / Opus, Google Gemini Pro, OpenAI o1/GPT-4) for Discovery (01), Architecture (02), and Governance (05). Use lightweight, cost-effective models (e.g., Claude Haiku, Gemini Flash, GPT-4o-mini) for safe code execution (03), test generation (04), and continuous evals (07).
3. **Anti-Flailing Circuit Breaker:** Agents are permitted a **maximum of 2 automated fix attempts** on failing tests. If still failing after attempt 2, the agent must halt, roll back uncommitted changes, and request human guidance.
4. **Context Discovery & Retrieval:** Never perform raw, recursive filesystem traversals to discover project rules. Call the context search tool (`search_context(intent)`) or check `INDEX.json` / `MAP.md` to load only the exact localized domain context needed.
5. **Prompt Caching:** Keep system instructions and standards static at the top of context to leverage provider prompt cache discounts (up to 90% savings).
6. **Bounded Tool Execution:** Truncate terminal outputs (e.g. `make test 2>&1 | tail -n 50`) and read specific line ranges to prevent context window saturation.
