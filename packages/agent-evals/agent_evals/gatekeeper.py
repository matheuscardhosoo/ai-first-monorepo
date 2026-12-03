"""
Lightweight Quality Gatekeeper for Pre-commit Hooks and CI Pipelines.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Enforces:
- Localized AGENTS.md relocations or modifications do not break the AI
  agent's ability to discover and retrieve the correct domain context (threshold >= 0.90).
"""

import sys
import os
import argparse
from typing import Optional, List

# Ensure sibling packages are importable
current_dir = os.path.dirname(os.path.abspath(__file__))
pkg_root = os.path.dirname(current_dir)
repo_root = os.path.dirname(os.path.dirname(pkg_root))

context_router_path = os.path.join(repo_root, "packages", "context-router")
common_path = os.path.join(repo_root, "packages", "common")

for p in (context_router_path, common_path):
    if p not in sys.path:
        sys.path.insert(0, p)

from context_router.api import search_context  # noqa: E402
from agent_evals.datasets import BENCHMARK_INTENTS  # noqa: E402
from agentic_validator import BaseAgenticValidator  # noqa: E402


class RetrievalGatekeeperValidator(BaseAgenticValidator):
    rule_name: str = "AI context retrieval accuracy gatekeeper"
    validator_name: str = "eval_gatekeeper"

    def __init__(
        self,
        repo_root: Optional[str] = None,
        args: Optional[argparse.Namespace] = None,
        threshold: float = 0.90,
        top_k: int = 3,
    ):
        super().__init__(repo_root=repo_root, args=args)
        self.threshold = getattr(args, "threshold", threshold) if args else threshold
        self.top_k = getattr(args, "top_k", top_k) if args else top_k

    def execute_validation(self):
        total = len(BENCHMARK_INTENTS)
        passed_count = 0

        for item in BENCHMARK_INTENTS:
            self.checked_count += 1
            res = search_context(intent=item.intent, top_k=self.top_k, repo_root=self.repo_root)
            primary = res.get("primary_domain")
            matched = [r["domain"] for r in res.get("results", [])]

            is_hit = (
                primary == item.expected_domain
                or primary in item.acceptable_domains
                or item.expected_domain in matched
            )

            if is_hit:
                passed_count += 1
            else:
                self.add_violation(
                    file=f"{item.expected_domain}/AGENTS.md",
                    rule="Context Retrieval Accuracy Threshold",
                    message=f"Intent '{item.intent}' resolved to '{primary}' (matched: {matched}); expected '{item.expected_domain}'",
                    fix=f"Update keywords or summary in {item.expected_domain}/AGENTS.md to match intent '{item.intent}'.",
                )

        accuracy = (passed_count / total) if total > 0 else 0.0
        self.metadata["accuracy"] = round(accuracy, 4)
        self.metadata["threshold"] = self.threshold
        self.metadata["passed_queries"] = passed_count
        self.metadata["total_queries"] = total

        if accuracy < self.threshold:
            # If accuracy is below threshold, ensure at least one general violation is recorded
            if not self.violations:
                self.add_violation(
                    file="INDEX.json",
                    rule="Accuracy Threshold Gate",
                    message=f"Overall retrieval accuracy {accuracy*100:.1f}% below required threshold {self.threshold*100:.1f}%.",
                    fix="Run 'make index-context' and audit domain keywords.",
                )


def run_gatekeeper(
    repo_root: str,
    threshold: float = 0.90,
    top_k: int = 3,
) -> int:
    """Convenience functional interface for tests and external callers."""
    validator = RetrievalGatekeeperValidator(repo_root=repo_root, threshold=threshold, top_k=top_k)
    return validator.run()


def main(args: Optional[List[str]] = None) -> int:
    parser = RetrievalGatekeeperValidator.create_parser()
    parser.add_argument("--threshold", type=float, default=0.90, help="Minimum accuracy rate (default: 0.90)")
    parser.add_argument("--top-k", type=int, default=3, help="Top-K search results to evaluate (default: 3)")
    parsed = parser.parse_args(args)

    threshold = 1.0 if parsed.strict else parsed.threshold
    validator = RetrievalGatekeeperValidator(
        repo_root=parsed.root,
        args=parsed,
        threshold=threshold,
        top_k=parsed.top_k,
    )
    return validator.run()


if __name__ == "__main__":
    sys.exit(main())
