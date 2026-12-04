#!/usr/bin/env python3
"""Print the average search_context payload size (tokens ~= chars // 4) over the eval intents.

Usage: python3 packages/context-router/scripts/measure_payload.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "packages", "context-router"))
sys.path.insert(0, os.path.join(REPO, "packages", "agent-evals"))

from agent_evals import BENCHMARK_INTENTS  # type: ignore[import-not-found]  # noqa: E402
from context_router.api import search_context  # noqa: E402


def main() -> int:
    sizes = [
        len(search_context(item.intent, repo_root=REPO, include_session=False)["synthesized_context"]) // 4
        for item in BENCHMARK_INTENTS
    ]
    print(f"intents={len(sizes)} avg_payload_tokens={sum(sizes) / len(sizes):.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
