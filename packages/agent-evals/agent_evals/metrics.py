"""
Evaluation metrics for AI agent context retrieval.

Every number here is measured from benchmark records: retrieval accuracy
(top-1, top-3, MRR, no-match), per-category accuracy, token counts and latency.
No cost or time-saving figure is derived from an assumption.
"""

from typing import Any, Dict, List, Optional

# A best_score below this value means "the router found no matching domain".
# 0.45 is just under the lowest best_score (0.458) of the 8 original keyword
# intents. It was derived from the positive intents, not tuned on the negatives.
# Harder positive intents (paraphrase, cross-domain) can score below it, so the
# report also prints positive_below_no_match_pct: the share of real questions
# this cutoff would wrongly call "no match".
NO_MATCH_SCORE: float = 0.45


def rank_of_expected(
    expected: Optional[str],
    acceptable: List[str],
    matched_domains: List[str],
) -> Optional[int]:
    """Return the 1-based rank of the first acceptable domain in the results, or None."""
    if expected is None:
        return None
    wanted = set(acceptable) | {expected}
    for idx, domain in enumerate(matched_domains, start=1):
        if domain in wanted:
            return idx
    return None


def is_no_match(best_score: float) -> bool:
    return best_score < NO_MATCH_SCORE


class EvalSummary:
    """Aggregated evaluation summary. Every field is measured."""

    def __init__(
        self,
        total_queries: int = 0,
        positive_queries: int = 0,
        negative_queries: int = 0,
        top1_accuracy_pct: float = 0.0,
        top_k_accuracy_pct: float = 0.0,
        mrr: float = 0.0,
        no_match_accuracy_pct: float = 0.0,
        positive_below_no_match_pct: float = 0.0,
        overall_accuracy_pct: float = 0.0,
        per_category: Optional[Dict[str, Dict[str, Any]]] = None,
        avg_raw_tokens: float = 0.0,
        avg_router_tokens: float = 0.0,
        tokens_saved_per_query: float = 0.0,
        token_reduction_rate_pct: float = 0.0,
        avg_raw_latency_ms: float = 0.0,
        avg_router_latency_ms: float = 0.0,
        latency_speedup_factor: float = 0.0,
        passed_threshold: bool = False,
    ):
        self.total_queries = total_queries
        self.positive_queries = positive_queries
        self.negative_queries = negative_queries
        self.top1_accuracy_pct = top1_accuracy_pct
        self.top_k_accuracy_pct = top_k_accuracy_pct
        self.mrr = mrr
        self.no_match_accuracy_pct = no_match_accuracy_pct
        self.positive_below_no_match_pct = positive_below_no_match_pct
        self.overall_accuracy_pct = overall_accuracy_pct
        self.per_category = per_category or {}
        self.avg_raw_tokens = avg_raw_tokens
        self.avg_router_tokens = avg_router_tokens
        self.tokens_saved_per_query = tokens_saved_per_query
        self.token_reduction_rate_pct = token_reduction_rate_pct
        self.avg_raw_latency_ms = avg_raw_latency_ms
        self.avg_router_latency_ms = avg_router_latency_ms
        self.latency_speedup_factor = latency_speedup_factor
        self.passed_threshold = passed_threshold

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_queries": self.total_queries,
            "positive_queries": self.positive_queries,
            "negative_queries": self.negative_queries,
            "top1_accuracy_pct": round(self.top1_accuracy_pct, 2),
            "top_k_accuracy_pct": round(self.top_k_accuracy_pct, 2),
            "mrr": round(self.mrr, 4),
            "no_match_accuracy_pct": round(self.no_match_accuracy_pct, 2),
            "positive_below_no_match_pct": round(self.positive_below_no_match_pct, 2),
            "overall_accuracy_pct": round(self.overall_accuracy_pct, 2),
            "per_category": self.per_category,
            "avg_raw_tokens": round(self.avg_raw_tokens, 1),
            "avg_router_tokens": round(self.avg_router_tokens, 1),
            "tokens_saved_per_query": round(self.tokens_saved_per_query, 1),
            "token_reduction_rate_pct": round(self.token_reduction_rate_pct, 2),
            "avg_raw_latency_ms": round(self.avg_raw_latency_ms, 2),
            "avg_router_latency_ms": round(self.avg_router_latency_ms, 2),
            "latency_speedup_factor": round(self.latency_speedup_factor, 1),
            "passed_threshold": self.passed_threshold,
        }


def calculate_eval_metrics(
    eval_records: List[Dict[str, Any]],
    accuracy_threshold: float = 0.90,
) -> EvalSummary:
    """
    Aggregate benchmark records.

    Positive intents (expected_domain is set) score top-1, top-3 and MRR.
    Negative intents (expected_domain is None) score no-match accuracy.
    The pass threshold applies to overall accuracy:
    (top-1 hits + correct no-matches) / all intents.
    """
    total = len(eval_records)
    if total == 0:
        return EvalSummary()

    pos = neg = top1_hits = top_k_hits = neg_hits = pos_below_cutoff = 0
    rr_sum = 0.0
    cats: Dict[str, Dict[str, int]] = {}
    raw_tok = router_tok = 0
    raw_lat = router_lat = 0.0

    for rec in eval_records:
        expected = rec["expected_domain"]
        router = rec["router"]
        cat = rec.get("category", "Uncategorized")
        bucket = cats.setdefault(cat, {"count": 0, "hits": 0})
        bucket["count"] += 1

        if expected is None:
            neg += 1
            if is_no_match(router.get("best_score", 0.0)):
                neg_hits += 1
                bucket["hits"] += 1
        else:
            pos += 1
            if is_no_match(router.get("best_score", 0.0)):
                pos_below_cutoff += 1
            acceptable = rec["acceptable_domains"]
            rank = rank_of_expected(expected, acceptable, router["matched_domains"])
            if router["primary_domain"] == expected or router["primary_domain"] in acceptable:
                top1_hits += 1
                bucket["hits"] += 1
            if rank is not None:
                top_k_hits += 1
                rr_sum += 1.0 / rank

        raw_tok += rec["raw"]["context_tokens"]
        router_tok += router["context_tokens"]
        raw_lat += rec["raw"]["duration_ms"]
        router_lat += router["duration_ms"]

    avg_raw_tok = raw_tok / total
    avg_router_tok = router_tok / total
    avg_raw_lat = raw_lat / total
    avg_router_lat = router_lat / total
    overall = (top1_hits + neg_hits) / total * 100.0

    return EvalSummary(
        total_queries=total,
        positive_queries=pos,
        negative_queries=neg,
        top1_accuracy_pct=(top1_hits / pos * 100.0) if pos else 0.0,
        top_k_accuracy_pct=(top_k_hits / pos * 100.0) if pos else 0.0,
        mrr=(rr_sum / pos) if pos else 0.0,
        no_match_accuracy_pct=(neg_hits / neg * 100.0) if neg else 0.0,
        positive_below_no_match_pct=(pos_below_cutoff / pos * 100.0) if pos else 0.0,
        overall_accuracy_pct=overall,
        per_category={
            name: {
                "count": b["count"],
                "accuracy_pct": round(b["hits"] / b["count"] * 100.0, 2),
            }
            for name, b in cats.items()
        },
        avg_raw_tokens=avg_raw_tok,
        avg_router_tokens=avg_router_tok,
        tokens_saved_per_query=max(0.0, avg_raw_tok - avg_router_tok),
        token_reduction_rate_pct=(
            (avg_raw_tok - avg_router_tok) / avg_raw_tok * 100.0 if avg_raw_tok > 0 else 0.0
        ),
        avg_raw_latency_ms=avg_raw_lat,
        avg_router_latency_ms=avg_router_lat,
        latency_speedup_factor=(avg_raw_lat / avg_router_lat) if avg_router_lat > 0 else 1.0,
        passed_threshold=(overall / 100.0) >= accuracy_threshold,
    )
