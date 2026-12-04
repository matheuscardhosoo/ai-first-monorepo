"""
Comprehensive CLI Runner and Reporter for Agent Context Retrieval Evaluations.
Generates Markdown summary tables and JSON evaluation artifacts from measured values only.
"""

import sys
import os
import argparse
import json
from typing import Optional

# Ensure package roots are in sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
pkg_root = os.path.dirname(current_dir)
repo_root = os.path.dirname(os.path.dirname(pkg_root))

if pkg_root not in sys.path:
    sys.path.insert(0, pkg_root)

context_router_path = os.path.join(repo_root, "packages", "context-router")
if context_router_path not in sys.path:
    sys.path.insert(0, context_router_path)

from agent_evals.benchmark import run_ab_benchmark, BenchmarkRunResult  # noqa: E402

# Measured overall accuracy 71.9%, rounded down to the nearest 5%.
RUNNER_THRESHOLD = 0.70


def render_markdown_report(result: BenchmarkRunResult) -> str:
    """Format benchmark results into GitHub-flavored markdown. Every figure is measured."""
    s = result.summary
    lines = [
        "# AI Context Router A/B Performance Evaluation Report",
        "",
        f"> **Scope:** {s.total_queries} intents ({s.positive_queries} with an expected domain, "
        f"{s.negative_queries} negative). The baseline is a **simulated raw traversal**: a script that "
        "mimics a naive agent. It is not a real agent run. Its numbers describe the simulator only.",
        "",
        "## 1. Per-Intent Matrix",
        "",
        "`TOP-3` means the expected domain was returned but not first. `FAIL` rows are kept on purpose: "
        "they are the gaps this dataset exists to show.",
        "",
        "| ID | Intent | Category | Expected | Router top-1 | Best score | Raw Tok | Router Tok | Status |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    for rec in result.records:
        negative = rec["expected_domain"] is None
        if rec["is_top1_hit"]:
            status = "PASS"
        elif rec["is_top_k_hit"] and not negative:
            status = "TOP-3"
        else:
            status = "FAIL"
        expected = "(no match)" if negative else f"`{rec['expected_domain']}`"
        lines.append(
            f"| `{rec['item_id']}` | {rec['intent']} | {rec['category']} | {expected} | "
            f"`{rec['router']['primary_domain']}` | {rec['router']['best_score']:.3f} | "
            f"{rec['raw']['context_tokens']:,} | {rec['router']['context_tokens']:,} | `{status}` |"
        )

    lines.extend([
        "",
        "## 2. Measured Cost and Latency (router vs simulated raw traversal)",
        "",
        "| Metric | Simulated raw traversal | Hybrid Context Router |",
        "| :--- | :--- | :--- |",
        f"| Average context size | {s.avg_raw_tokens:,.0f} tokens | {s.avg_router_tokens:,.0f} tokens |",
        f"| Input tokens saved per query | - | {s.tokens_saved_per_query:,.0f} ({s.token_reduction_rate_pct:.1f}%) |",
        f"| Retrieval latency | {s.avg_raw_latency_ms:.1f}ms | {s.avg_router_latency_ms:.1f}ms ({s.latency_speedup_factor:.1f}x) |",
        "",
        "## 3. Retrieval Accuracy (Hybrid Context Router)",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Top-1 accuracy | **{s.top1_accuracy_pct:.1f}%** |",
        f"| Top-3 accuracy | **{s.top_k_accuracy_pct:.1f}%** |",
        f"| MRR | **{s.mrr:.3f}** |",
        f"| No-match accuracy | **{s.no_match_accuracy_pct:.1f}%** |",
        f"| Positive intents below the no-match cutoff (would be wrongly called no-match) | "
        f"{s.positive_below_no_match_pct:.1f}% |",
        f"| Overall accuracy (top-1 hits + correct no-matches) | **{s.overall_accuracy_pct:.1f}%** |",
        "",
        "| Category | Intents | Accuracy |",
        "| :--- | :--- | :--- |",
    ])
    for name in sorted(s.per_category):
        row = s.per_category[name]
        lines.append(f"| {name} | {row['count']} | {row['accuracy_pct']:.1f}% |")
    lines.append("")

    return "\n".join(lines)


def main(args: Optional[list] = None):
    parser = argparse.ArgumentParser(description="AI Agent Retrieval Evaluation & Benchmark Suite")
    parser.add_argument("--root", type=str, default=None, help="Monorepo root path")
    parser.add_argument("--threshold", type=float, default=RUNNER_THRESHOLD, help="Overall accuracy threshold")
    parser.add_argument("--json", action="store_true", help="Output raw JSON results")
    parser.add_argument("--output", type=str, default=None, help="Path to write markdown evaluation artifact")

    parsed = parser.parse_args(args)
    target_root = parsed.root or repo_root

    result = run_ab_benchmark(repo_root=target_root, accuracy_threshold=parsed.threshold)

    if parsed.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        report_md = render_markdown_report(result)
        print(report_md)

        if parsed.output:
            os.makedirs(os.path.dirname(os.path.abspath(parsed.output)), exist_ok=True)
            with open(parsed.output, "w", encoding="utf-8") as f:
                f.write(report_md)
            print(f"\n[evals] Report written to: {parsed.output}")

    sys.exit(0 if result.summary.passed_threshold else 1)


if __name__ == "__main__":
    main()
