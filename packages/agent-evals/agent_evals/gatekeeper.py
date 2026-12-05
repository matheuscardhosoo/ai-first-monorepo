"""
Lightweight Quality Gatekeeper for Pre-commit Hooks and CI Pipelines.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Enforces:
- Localized AGENTS.md relocations or modifications do not break the AI
  agent's ability to discover and retrieve the correct domain context (overall threshold).
- No intent's expected-domain rank gets worse than in expected.json (golden regression gate).
"""

import sys
import os
import argparse
import json
from typing import Any, Dict, List, Optional, Tuple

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
from agent_evals.metrics import is_no_match, rank_of_expected  # noqa: E402
from agentic_validator import BaseAgenticValidator  # noqa: E402

# Top-3 + no-match accuracy threshold: measured 87.5% (28 of 32 intents hit in the top 3 or
# correctly no-match), rounded down to the nearest 5%. See the eval reports in docs/evals/.
# Raise it only when the measured value rises.
DEFAULT_THRESHOLD: float = 0.85
DEFAULT_GOLDEN_PATH: str = os.path.join(pkg_root, "expected.json")
ACCEPT_REMINDER = "Commit with a PR note explaining why the new ranking is better."


def _worse(old_rank: Optional[int], new_rank: Optional[int]) -> bool:
    """Return True when new_rank is a worse rank than old_rank (None means not found = worst)."""
    if old_rank is None:
        return False
    if new_rank is None:
        return True
    return new_rank > old_rank


def build_golden(repo_root: str, top_k: int = 3) -> Dict[str, Dict[str, Any]]:
    """Run every benchmark intent and return the current result per intent ID."""
    golden: Dict[str, Dict[str, Any]] = {}
    for item in BENCHMARK_INTENTS:
        res = search_context(intent=item.intent, top_k=top_k, repo_root=repo_root)
        matched = [r["domain"] for r in res.get("results", [])]
        entry: Dict[str, Any] = {
            "top1_domain": res.get("primary_domain"),
            "rank": rank_of_expected(item.expected_domain, item.acceptable_domains, matched),
        }
        if item.expected_domain is None:
            entry["no_match"] = is_no_match(res.get("best_score", 0.0))
        golden[item.item_id] = entry
    return golden


def find_regressions(
    golden: Dict[str, Dict[str, Any]],
    current: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Compare current results with the golden file. Return one record per regressed intent."""
    found: List[Dict[str, Any]] = []
    for intent_id in sorted(golden):
        old = golden[intent_id]
        new = current.get(intent_id)
        if new is None:
            found.append({"intent_id": intent_id, "reason": "intent missing from current run"})
            continue
        if old.get("no_match") is True and new.get("no_match") is not True:
            found.append(
                {
                    "intent_id": intent_id,
                    "reason": "negative intent no longer resolves to no-match",
                    "expected_no_match": True,
                    "got_no_match": bool(new.get("no_match")),
                }
            )
        elif _worse(old.get("rank"), new.get("rank")):
            found.append(
                {
                    "intent_id": intent_id,
                    "reason": "expected-domain rank got worse",
                    "expected_rank": old.get("rank"),
                    "got_rank": new.get("rank"),
                    "expected_top1": old.get("top1_domain"),
                    "got_top1": new.get("top1_domain"),
                }
            )
    return found


def load_golden(path: str) -> Tuple[Dict[str, Dict[str, Any]], Optional[str]]:
    """Read expected.json. Return (golden, error); error is None when the file is usable."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}, "expected.json is missing or not valid JSON."
    if not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
        return {}, "expected.json is not a JSON object of intent ID -> result object."
    return data, None


def gate_accuracy(current: Dict[str, Dict[str, Any]]) -> Tuple[int, int]:
    """Count intents whose expected domain is in the top k, or that correctly resolve to no-match."""
    passed = 0
    for item in BENCHMARK_INTENTS:
        entry = current[item.item_id]
        if item.expected_domain is None:
            passed += bool(entry.get("no_match"))
        else:
            passed += entry["rank"] is not None
    return passed, len(BENCHMARK_INTENTS)


def describe_changes(
    golden: Dict[str, Dict[str, Any]], current: Dict[str, Dict[str, Any]]
) -> List[str]:
    """One line per intent whose rank or no-match result differs between golden and current."""
    lines: List[str] = []
    for intent_id in sorted(set(golden) | set(current)):
        old, new = golden.get(intent_id), current.get(intent_id)
        if new is None:
            lines.append(f"{intent_id}: removed")
        elif old is None:
            lines.append(f"{intent_id}: new intent, rank {new.get('rank')}")
        elif old.get("rank") != new.get("rank"):
            lines.append(f"{intent_id}: rank {old.get('rank')} -> {new.get('rank')}")
        elif old.get("no_match") != new.get("no_match"):
            lines.append(f"{intent_id}: no_match {old.get('no_match')} -> {new.get('no_match')}")
    return lines


class RetrievalGatekeeperValidator(BaseAgenticValidator):
    rule_name: str = "AI context retrieval accuracy gatekeeper"
    validator_name: str = "eval_gatekeeper"

    def __init__(
        self,
        repo_root: Optional[str] = None,
        args: Optional[argparse.Namespace] = None,
        threshold: float = DEFAULT_THRESHOLD,
        top_k: int = 3,
        golden_path: Optional[str] = None,
    ):
        super().__init__(repo_root=repo_root, args=args)
        self.threshold = getattr(args, "threshold", threshold) if args else threshold
        self.top_k = getattr(args, "top_k", top_k) if args else top_k
        self.golden_path = golden_path or DEFAULT_GOLDEN_PATH

    def execute_validation(self):
        current = build_golden(self.repo_root, top_k=self.top_k)
        passed_count, total = gate_accuracy(current)
        self.checked_count += total

        accuracy = (passed_count / total) if total > 0 else 0.0
        self.metadata["top3_or_no_match_accuracy"] = round(accuracy, 4)
        self.metadata["threshold"] = self.threshold
        self.metadata["passed_queries"] = passed_count
        self.metadata["total_queries"] = total

        golden, error = load_golden(self.golden_path)
        if error is not None:
            self.add_violation(
                file=os.path.relpath(self.golden_path, self.repo_root),
                rule="Golden Regression Gate",
                message=error,
                fix="Run 'make eval-accept' and commit the result with a PR note.",
            )
        for reg in find_regressions(golden, current):
            self.add_violation(
                file=os.path.relpath(self.golden_path, self.repo_root),
                rule="Golden Regression Gate",
                message=f"{reg['intent_id']}: " + json.dumps(reg, sort_keys=True),
                fix="Fix the ranking regression. Run 'make eval-accept' only if the new ranking is the wanted one.",
            )
        for intent_id in sorted(set(current) - set(golden)) if golden else []:
            self.add_violation(
                file=os.path.relpath(self.golden_path, self.repo_root),
                rule="Golden Regression Gate",
                message=f"{intent_id}: intent is not in expected.json.",
                fix="Run 'make eval-accept' and commit the result with a PR note.",
            )

        if accuracy < self.threshold:
            self.add_violation(
                file="INDEX.json",
                rule="Accuracy Threshold Gate",
                message=f"Top-3 + no-match accuracy {accuracy*100:.1f}% below required threshold {self.threshold*100:.1f}%.",
                fix="Run 'make index-context' and audit domain keywords.",
            )


def run_gatekeeper(
    repo_root: str,
    threshold: float = DEFAULT_THRESHOLD,
    top_k: int = 3,
    golden_path: Optional[str] = None,
) -> int:
    """Convenience functional interface for tests and external callers."""
    validator = RetrievalGatekeeperValidator(
        repo_root=repo_root, threshold=threshold, top_k=top_k, golden_path=golden_path
    )
    return validator.run()


def accept(
    repo_root: str,
    golden_path: Optional[str] = None,
    top_k: int = 3,
    threshold: float = DEFAULT_THRESHOLD,
    force: bool = False,
) -> int:
    """Rewrite expected.json from the current results.

    Prints every rank change first. Refuses (exit 1, file untouched) when the
    current run is below the gate threshold, unless force is True.
    """
    path = golden_path or DEFAULT_GOLDEN_PATH
    current = build_golden(repo_root, top_k=top_k)
    old, _ = load_golden(path)
    changes = describe_changes(old, current)
    for line in changes:
        print(f"[eval-accept] {line}")
    if not changes:
        print("[eval-accept] No rank changes.")
    passed, total = gate_accuracy(current)
    accuracy = passed / total if total else 0.0
    if accuracy < threshold and not force:
        print(
            f"[eval-accept] Refused: top-3 + no-match accuracy {accuracy*100:.1f}% is below "
            f"the threshold {threshold*100:.1f}%. Fix the ranking, or pass --force."
        )
        return 1
    with open(path, "w", encoding="utf-8") as f:
        json.dump(current, f, indent=2, sort_keys=True)
        f.write("\n")
    print(f"[eval-accept] Wrote {len(current)} intents to {os.path.relpath(path, repo_root)}")
    print(f"[eval-accept] {ACCEPT_REMINDER}")
    return 0


def main(args: Optional[List[str]] = None) -> int:
    parser = RetrievalGatekeeperValidator.create_parser()
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD, help="Minimum overall accuracy")
    parser.add_argument("--top-k", type=int, default=3, help="Top-K search results to evaluate (default: 3)")
    parser.add_argument("--golden", type=str, default=None, help="Path to expected.json")
    parser.add_argument("--accept", action="store_true", help="Rewrite expected.json from current results")
    parser.add_argument("--force", action="store_true", help="With --accept: write even below the threshold")
    parsed = parser.parse_args(args)

    if parsed.accept:
        return accept(
            parsed.root or repo_root,
            golden_path=parsed.golden,
            top_k=parsed.top_k,
            threshold=parsed.threshold,
            force=parsed.force,
        )

    threshold = 1.0 if parsed.strict else parsed.threshold
    validator = RetrievalGatekeeperValidator(
        repo_root=parsed.root,
        args=parsed,
        threshold=threshold,
        top_k=parsed.top_k,
        golden_path=parsed.golden,
    )
    return validator.run()


if __name__ == "__main__":
    sys.exit(main())
