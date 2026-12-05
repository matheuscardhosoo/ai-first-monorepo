"""
Benchmark intents and ground truth for AI context retrieval.

The questions live in 2 JSON files (a list of `BenchmarkItem.to_dict()` objects each):
- `.ai/template-sync/evals-shared.json`: questions about the shared packages and the shared rules.
  Template updates own this file.
- `packages/agent-evals/datasets-product.json`: questions about this product's own domains.
  Onboarding resets it to `[]`; add at least 2 questions per new domain.
"""

import json
import os
from typing import List, Dict, Any, Optional

PKG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(os.path.dirname(PKG_ROOT))
SHARED_FILE = os.path.join(".ai", "template-sync", "evals-shared.json")
PRODUCT_FILE = os.path.join("packages", "agent-evals", "datasets-product.json")
_KEYS = ("item_id", "intent", "expected_domain", "acceptable_domains", "category", "description")


class BenchmarkItem:
    def __init__(
        self,
        item_id: str,
        intent: str,
        expected_domain: Optional[str],
        acceptable_domains: List[str],
        category: str,
        description: str,
    ):
        self.item_id = item_id
        self.intent = intent
        self.expected_domain = expected_domain
        self.acceptable_domains = acceptable_domains
        self.category = category
        self.description = description

    def to_dict(self) -> Dict[str, Any]:
        return {
            "item_id": self.item_id,
            "intent": self.intent,
            "expected_domain": self.expected_domain,
            "acceptable_domains": self.acceptable_domains,
            "category": self.category,
            "description": self.description,
        }


def _read_items(path: str) -> List[BenchmarkItem]:
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError(f"{path}: must hold a JSON list of question objects")
    items: List[BenchmarkItem] = []
    for index, raw in enumerate(data):
        if not isinstance(raw, dict) or set(raw) != set(_KEYS):
            raise ValueError(f"{path}: question {index} must have exactly the keys " + ", ".join(_KEYS))
        domain = raw["expected_domain"]
        acceptable = raw["acceptable_domains"]
        if not (domain is None or isinstance(domain, str)) or not isinstance(acceptable, list):
            raise ValueError(f"{path}: question {index} has a bad expected_domain or acceptable_domains")
        items.append(
            BenchmarkItem(
                item_id=str(raw["item_id"]),
                intent=str(raw["intent"]),
                expected_domain=domain,
                acceptable_domains=[str(d) for d in acceptable],
                category=str(raw["category"]),
                description=str(raw["description"]),
            )
        )
    return items


def load_benchmark(repo_root: str = REPO_ROOT) -> List[BenchmarkItem]:
    """The shared questions plus the product questions, sorted by id. A duplicate id is an error."""
    items = _read_items(os.path.join(repo_root, SHARED_FILE)) + _read_items(os.path.join(repo_root, PRODUCT_FILE))
    ids = [item.item_id for item in items]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError("duplicate question ids in the shared and product files: " + ", ".join(duplicates))
    return sorted(items, key=lambda item: item.item_id)


BENCHMARK_INTENTS: List[BenchmarkItem] = load_benchmark()
