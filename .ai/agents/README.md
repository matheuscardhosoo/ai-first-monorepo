# Agent personas

The subagent definitions moved to `.claude/agents/<name>.md`. Claude Code loads them natively. Each file pins the model tier in its `model:` frontmatter, as set by `.ai/cost-optimization.md` (Lever 2).

| Role | Skill | Model |
| :--- | :--- | :--- |
| `product-manager` | `discovery` | opus |
| `staff-architect` | `tech-design` | opus |
| `senior-engineer` | `implement-issue` | sonnet |
| `qa-engineer` | `test-validation` | sonnet |
| `gatekeeper` | `review-pr` | opus |
| `sre-healer` | `debug-rca` | sonnet |
| `evaluator` | `tech-debt-audit` | haiku |

Edit the files in `.claude/agents/`. `make check-agent-docs` checks that each has `name`, `description` and `model`.
