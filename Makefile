# AI-First Monorepo: Polyglot Task Orchestrator
# Standard unified interface for human developers and autonomous AI agents.

SHELL := /bin/bash
.DEFAULT_GOAL := help

# Colors for terminal output
CYAN := \033[36m
RESET := \033[0m

.PHONY: help
help: ## Display available commands
	@echo -e "$(CYAN)AI-First Polyglot Monorepo Build System$(RESET)"
	@echo "Usage: make [target] [DOMAIN=<relative-path>]"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(CYAN)%-20s$(RESET) %s\n", $$1, $$2}'

.PHONY: check-locks
check-locks: ## Audit docs/plans/ and origin's lock registry for file lock conflicts
	@python3 .ai/scripts/check-locks.py

.PHONY: check-locks-diff
check-locks-diff: ## Fail when the branch diff since BASE changes a path another plan locks (usage: make check-locks-diff [BASE=origin/master])
	@python3 .ai/scripts/check-locks.py --diff "$(or $(BASE),origin/master)"

.PHONY: lock-acquire
lock-acquire: ## Lock a plan's locked_files in origin's refs/ai-locks/* (usage: make lock-acquire PLAN=PLAN-AIF-NN-01)
	@if [ -z "$(PLAN)" ]; then echo "Error: PLAN variable not set. E.g. make lock-acquire PLAN=PLAN-AIF-NN-01"; exit 2; fi
	@python3 .ai/scripts/lock-acquire.py "$(PLAN)"

.PHONY: lock-release
lock-release: ## Release every registry lock of a plan (usage: make lock-release PLAN=PLAN-AIF-NN-01)
	@if [ -z "$(PLAN)" ]; then echo "Error: PLAN variable not set. E.g. make lock-release PLAN=PLAN-AIF-NN-01"; exit 2; fi
	@python3 .ai/scripts/lock-release.py "$(PLAN)"

.PHONY: lock-adopt
lock-adopt: ## Lock every in_progress plan found on origin's branches once; never steals (usage: make lock-adopt [DRY_RUN=1])
	@python3 .ai/scripts/lock-adopt.py $(if $(filter 1,$(DRY_RUN)),--dry-run,)

.PHONY: agent-heartbeat
agent-heartbeat: ## Renew every registry lock of a plan for 4 h (usage: make agent-heartbeat PLAN=PLAN-AIF-NN-01)
	@if [ -z "$(PLAN)" ]; then echo "Error: PLAN variable not set. E.g. make agent-heartbeat PLAN=PLAN-AIF-NN-01"; exit 2; fi
	@python3 .ai/scripts/lock_registry.py heartbeat "$(PLAN)"

# Runs once per make invocation before lint, test and verify. Only when AI_PLAN_ID is set;
# --soft turns every heartbeat failure into a warning, so it never fails a gate.
.PHONY: agent-heartbeat-auto
agent-heartbeat-auto:
	@if [ -n "$$AI_PLAN_ID" ]; then python3 .ai/scripts/lock_registry.py heartbeat --soft "$$AI_PLAN_ID"; fi

.PHONY: agent-start
agent-start: ## Create ../<repo>-wt/<plan-id> from origin/master, write the plan, take its locks (usage: make agent-start ISSUE=38)
	@if [ -z "$(ISSUE)" ]; then echo "Error: ISSUE variable not set. E.g. make agent-start ISSUE=38"; exit 2; fi
	@python3 .ai/scripts/agent-start.py "$(ISSUE)"

.PHONY: agent-finish
agent-finish: ## Set plan status, release locks, remove the worktree if merged (usage: make agent-finish PLAN=<id> [STATUS=failed] [FORCE=1])
	@if [ -z "$(PLAN)" ]; then echo "Error: PLAN variable not set. E.g. make agent-finish PLAN=PLAN-AIF-NN-01"; exit 2; fi
	@python3 .ai/scripts/agent-finish.py "$(PLAN)" $(if $(STATUS),--status=$(STATUS),) $(if $(filter 1,$(FORCE)),--force,)

.PHONY: locks
locks: ## Show origin's lock registry: path, plan, agent, host, age, time left, state (read-only)
	@python3 .ai/scripts/locks.py

.PHONY: unlock
unlock: ## Human only: clear a plan's registry locks; a live lease needs FORCE=1 (usage: make unlock PLAN=<id> [FORCE=1])
	@if [ -z "$(PLAN)" ]; then echo "Error: PLAN variable not set. E.g. make unlock PLAN=PLAN-AIF-NN-01"; exit 2; fi
	@python3 .ai/scripts/unlock.py "$(PLAN)" $(if $(filter 1,$(FORCE)),--force,)

.PHONY: check-boundaries
check-boundaries: ## Check domain boundaries (no packages -> apps, public contracts, no cycles)
	@python3 .ai/scripts/check-boundaries.py

.PHONY: check-knowledge
check-knowledge: ## Check lessons-learned entries (date, evidence, rule, enforcement) and CHANGELOG [Unreleased]
	@python3 .ai/scripts/check-knowledge.py

.PHONY: check-context-budget
check-context-budget: ## Check AGENTS.md files stay inside their size budget
	@python3 .ai/scripts/check-context-budget.py

.PHONY: check-index
check-index: ## Check that INDEX.json and MAP.md match the AGENTS.md files
	@python3 .ai/scripts/check-index.py

.PHONY: check-agent-docs
check-agent-docs: ## Check that tool-specific instruction files only wrap AGENTS.md
	@python3 .ai/scripts/check-agent-docs.py

.PHONY: onboard
onboard: ## Turn a new copy of the template into your repository (usage: make onboard NAME=invoice-hub OWNER=acme DESCRIPTION="..." PREFIX=INV [PREVIEW=1])
	@# make exports command-line variables, so the script reads NAME, OWNER, DESCRIPTION, PREFIX, PREVIEW from its environment.
	@python3 .ai/scripts/onboard.py

.PHONY: template-update
template-update: ## Propose the latest template release as 1 pull request on template/update (usage: make template-update [DRY_RUN=1] [TEMPLATE_URL=<url or path>])
	@# make exports command-line variables, so the script reads DRY_RUN and TEMPLATE_URL from its environment.
	@python3 .ai/scripts/template-update.py

.PHONY: check-template
check-template: ## Check every tracked file is in exactly 1 group of .ai/template-sync/files.json (prints SKIP in a product repository)
	@python3 .ai/scripts/check-template.py

.PHONY: release-check
release-check: ## Fail unless every workflow run of the origin/master HEAD is green and check-template passes (needs gh; not part of verify)
	@python3 .ai/scripts/release-check.py

.PHONY: check-pr-body
check-pr-body: ## Check a PR body against .ai/templates/06-pull-request.md (usage: make check-pr-body BODY=<file> [BRANCH=<head branch>])
	@if [ -z "$(BODY)" ]; then echo "Error: BODY variable not set. E.g. make check-pr-body BODY=/tmp/body.md"; exit 2; fi
	@python3 .ai/scripts/check-pr-body.py "$(BODY)" $(if $(BRANCH),--branch "$(BRANCH)")

.PHONY: nightly-queue
nightly-queue: ## Print the nightly work queue as JSON (needs gh + origin; not part of verify)
	@python3 .ai/scripts/nightly-queue.py

.PHONY: review-loop-next
review-loop-next: ## Print the next review-loop step as JSON (usage: make review-loop-next STATE=<file>; not part of verify)
	@if [ -z "$(STATE)" ]; then echo "Error: STATE variable not set. E.g. make review-loop-next STATE=packages/common/tests/fixtures/loop-gate-red.json"; exit 2; fi
	@python3 .ai/scripts/review-loop-next.py --state "$(STATE)"

.PHONY: review-calibration
review-calibration: ## Write docs/evals/EVAL-<date>-review-loop.md from reactions on merged PRs (usage: make review-calibration [SINCE=YYYY-MM-DD]; needs gh; not part of verify)
	@python3 .ai/scripts/review-calibration.py $(if $(SINCE),--since "$(SINCE)")

.PHONY: review-score
review-score: ## Score one review round (usage: make review-score FINDINGS=<file> [PREVIOUS=<file>] [VERIFY_FAILED=1])
	@if [ -z "$(FINDINGS)" ]; then echo "Error: FINDINGS variable not set. E.g. make review-score FINDINGS=docs/plans/PLAN-X-01.reviews.json"; exit 2; fi
	@python3 .ai/scripts/review-score.py "$(FINDINGS)" $(if $(PREVIOUS),--previous "$(PREVIOUS)") $(if $(VERIFY_FAILED),--verify-failed)

.PHONY: check-pr-template-sync
check-pr-template-sync: ## Check .github/pull_request_template.md is a copy of .ai/templates/06-pull-request.md
	@python3 .ai/scripts/check-pr-body.py --check-template-sync

.PHONY: check-docs
check-docs: ## Check the human guide (README, docs/guide) matches the Makefile, skills, agents and paths
	@python3 .ai/scripts/check-docs.py

.PHONY: install-agents
install-agents: ## Generate MCP configs for Claude Code, Cursor and Gemini from .ai/mcp/servers.json
	@python3 .ai/scripts/sync-mcp-configs.py

.PHONY: check-mcp-configs
check-mcp-configs: ## Check generated MCP configs match .ai/mcp/servers.json
	@python3 .ai/scripts/sync-mcp-configs.py --check

.PHONY: lint
lint: agent-heartbeat-auto ## Run linting across all domains (polyglot dispatch)
	@.ai/scripts/run-domains.sh lint

.PHONY: type-check
type-check: ## Run type checking across all domains
	@.ai/scripts/run-domains.sh type-check

.PHONY: test
test: agent-heartbeat-auto ## Run test suites across all domains
	@.ai/scripts/run-domains.sh test

.PHONY: test-domain
test-domain: ## Run test suite for a specific domain (usage: make test-domain DOMAIN=packages/auth)
	@if [ -z "$(DOMAIN)" ]; then echo "Error: DOMAIN variable not set. E.g. make test-domain DOMAIN=packages/auth"; exit 1; fi
	@.ai/scripts/run-domains.sh test "$(DOMAIN)"

.PHONY: build
build: ## Build all apps and packages
	@.ai/scripts/run-domains.sh build

.PHONY: verify
verify: agent-heartbeat-auto check-locks check-locks-diff check-boundaries cycles check-agent-docs check-context-budget check-index check-docs check-knowledge check-template check-mcp-configs check-pr-template-sync lint type-check test eval-gate ## Run every gate; exits non-zero on any failure
	@echo "verify: all gates passed."

.PHONY: clean
clean: ## Clean build artifacts and caches
	@echo "Cleaning temporary files and caches..."
	@find . -type d -name "node_modules" -prune -o -type d -name ".turbo" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "target" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "dist" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "build" -exec rm -rf {} + 2>/dev/null || true
	@echo "Clean complete."

.PHONY: tree
tree: ## Display directory structure ignoring hidden files and build caches
	@echo "Monorepo Directory Structure:"
	@find . -maxdepth 3 -not -path '*/.*' -not -path './node_modules*' -not -path './target*' -not -path './dist*' | sort | sed -e 's/[^-][^\/]*\//  |/g' -e 's/|\([^ ]\)/|-- \1/'

.PHONY: context
context: ## Pack domain files into a clean text stream for AI prompts (usage: make context DOMAIN=packages/auth)
	@if [ -z "$(DOMAIN)" ]; then echo "Error: DOMAIN variable not set. E.g. make context DOMAIN=packages/auth"; exit 1; fi
	@echo "=== Context for $(DOMAIN) ==="
	@find $(DOMAIN) -type f -not -path '*/.*' -not -path '*/node_modules/*' -not -path '*/target/*' -not -path '*/dist/*' | while read f; do \
		echo ""; \
		echo "--- FILE: $$f ---"; \
		cat "$$f"; \
	done

.PHONY: web-context
web-context: ## Print a paste-ready bundle for web chats
	@cat AGENTS.md .ai/skills/architecture-standards/SKILL.md

.PHONY: context-budget
context-budget: ## Estimate token count and file sizes for a domain (usage: make context-budget DOMAIN=packages/auth)
	@if [ -z "$(DOMAIN)" ]; then echo "Error: DOMAIN variable not set. E.g. make context-budget DOMAIN=packages/auth"; exit 1; fi
	@python3 .ai/scripts/context-budget.py "$(DOMAIN)"

.PHONY: index-context
index-context: ## Scan monorepo, regenerate INDEX.json and MAP.md, and update vector index
	@PYTHONPATH="packages/context-router:$$PYTHONPATH" python3 packages/context-router/context_router/cli.py index

.PHONY: search-context
search-context: ## Hybrid search across distributed AGENTS.md (usage: make search-context INTENT="Implement auth middleware")
	@if [ -z "$(INTENT)" ]; then echo "Error: INTENT variable not set. E.g. make search-context INTENT=\"Implement auth middleware\""; exit 1; fi
	@PYTHONPATH="packages/context-router:$$PYTHONPATH" python3 packages/context-router/context_router/cli.py search "$(INTENT)"

.PHONY: sync-context
sync-context: ## Granularly sync context index and update modified AGENTS.md files
	@PYTHONPATH="packages/context-router:$$PYTHONPATH" python3 packages/context-router/context_router/cli.py sync

.PHONY: watch-context
watch-context: ## Start continuous file watcher to auto-reindex AGENTS.md on change
	@PYTHONPATH="packages/context-router:$$PYTHONPATH" python3 packages/context-router/context_router/cli.py watch

.PHONY: eval
eval: ## Run full benchmark (simulated raw traversal vs Hybrid Router)
	@PYTHONPATH="packages/agent-evals:packages/context-router:$$PYTHONPATH" python3 packages/agent-evals/agent_evals/runner.py

.PHONY: eval-gate
eval-gate: ## Run retrieval gate: overall threshold plus per-intent golden regression check
	@PYTHONPATH="packages/agent-evals:packages/context-router:$$PYTHONPATH" python3 packages/agent-evals/agent_evals/gatekeeper.py

.PHONY: eval-accept
eval-accept: ## Rewrite packages/agent-evals/expected.json from current results (commit with a PR note)
	@PYTHONPATH="packages/agent-evals:packages/context-router:$$PYTHONPATH" python3 packages/agent-evals/agent_evals/gatekeeper.py --accept

.PHONY: eval-agents
eval-agents: ## (costs money) Real-agent A/B; N=2 runs per arm (vars: N ARMS TASKS MODEL BUDGET; CONFIRM=1 to run)
	@PYTHONPATH="packages/agent-evals:$$PYTHONPATH" python3 packages/agent-evals/agent_evals/ab_eval.py run \
		--n "$(or $(N),2)" --arms "$(or $(ARMS),none router router+codegraph)" --tasks "$(TASKS)" \
		--model "$(or $(MODEL),sonnet)" --budget "$(or $(BUDGET),1)" $(if $(filter 1,$(CONFIRM)),--confirm)

.PHONY: install-hooks
install-hooks: ## Enable the git pre-commit hook in .githooks (run once after cloning)
	@git config core.hooksPath .githooks
	@echo "AI-First pre-commit hooks configured successfully."

# Code intelligence: the optional CodeGraph layer (ADR 0004). Each target skips when codegraph is not installed.
CODEGRAPH_SKIP = echo "SKIP: codegraph not installed — see docs/code-intelligence.md"
CODEGRAPH_DIFF_AFFECTED = git diff --name-only $${BASE:-origin/master}...HEAD | codegraph affected --stdin --quiet

.PHONY: code-index
code-index: ## (human-run) Build/refresh the code graph
	@if ! command -v codegraph >/dev/null 2>&1; then $(CODEGRAPH_SKIP); \
	elif [ -d .codegraph ]; then codegraph sync; \
	else codegraph init; fi

.PHONY: affected
affected: ## List the files the branch diff can reach (usage: make affected [BASE=origin/master])
	@if ! command -v codegraph >/dev/null 2>&1; then $(CODEGRAPH_SKIP); else $(CODEGRAPH_DIFF_AFFECTED); fi

.PHONY: test-affected
test-affected: ## Run only the Python test files the branch diff can reach (usage: make test-affected [BASE=origin/master])
	@if ! command -v codegraph >/dev/null 2>&1; then $(CODEGRAPH_SKIP); exit 0; fi; \
	files=$$($(CODEGRAPH_DIFF_AFFECTED) | grep -E '(^|/)(test_[^/]*|[^/]*_test)\.py$$' \
		| while read -r f; do if [ -f "$$f" ]; then echo "$$f"; fi; done); \
	if [ -z "$$files" ]; then echo "test-affected: no affected Python test files"; exit 0; fi; \
	python3 -m pytest -q $$files

.PHONY: cycles
cycles: ## Fail on circular imports found by the code graph (skips without codegraph or without a .codegraph/ index)
	@if ! command -v codegraph >/dev/null 2>&1; then $(CODEGRAPH_SKIP); \
	elif [ ! -d .codegraph ]; then echo "SKIP: no .codegraph/ index — run make code-index (see docs/code-intelligence.md)"; \
	else codegraph cycles; fi

# Product-only targets live in Makefile.local (starter file, absent in the template).
-include Makefile.local
