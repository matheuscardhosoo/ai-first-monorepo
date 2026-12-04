#!/usr/bin/env python3
"""
Next step of the implement-review loop for one issue (SPEC-003 section 2.4, slice S4).

Usage:
    review-loop-next.py --state <state.json>

State (written by the orchestrator from the plan and PLAN-<ID>-01.reviews.json):
    {"gate": "green"|"red", "fix_attempts": int, "round": int, "max_rounds": int,
     "score": <Score from review-score.py> | null, "open_findings": [finding id, ...]  (optional)}

`round` is the current round. With `score: null` the round has not been reviewed yet.
With a score, the score belongs to that round.

Output (stdout, JSON): {"action", "round", "max_rounds", "verdict", "open_findings", "reason"}
    action: back-to-implementer | review | fix | mark-ready | stop

Exit codes: 0 = decision printed, 2 = invalid input (the message names the field).
Stdlib only. The script decides the loop state, so no agent decides it by judgment.
"""

import argparse
import json
import sys
from typing import Any, Dict, List, Optional

GATES = ("green", "red")
VERDICTS = ("READY", "FIX", "NEEDS-HUMAN", "FAILED")
MAX_FIX_ATTEMPTS = 2  # circuit breaker (AGENTS.md hard rule 9)


class InputError(ValueError):
    """Invalid loop state; the message names the field."""


def _require_int(state: Dict[str, Any], key: str, minimum: int) -> int:
    if key not in state:
        raise InputError(f"{key}: missing required field")
    value = state[key]
    if not isinstance(value, int) or isinstance(value, bool):
        raise InputError(f"{key}: expected int, got {type(value).__name__}")
    if value < minimum:
        raise InputError(f"{key}: must be >= {minimum}, got {value}")
    return value


def validate(state: Any) -> Dict[str, Any]:
    """Check the loop state. Raises InputError naming the bad field."""
    if not isinstance(state, dict):
        raise InputError("<root>: expected a JSON object")
    if "gate" not in state:
        raise InputError("gate: missing required field")
    if state["gate"] not in GATES:
        raise InputError(f"gate: unknown value {state['gate']!r}; allowed: {', '.join(GATES)}")
    _require_int(state, "fix_attempts", 0)
    max_rounds = _require_int(state, "max_rounds", 1)
    current = _require_int(state, "round", 1)
    if current > max_rounds:
        raise InputError(f"round: {current} is above max_rounds {max_rounds}")
    if "score" not in state:
        raise InputError("score: missing required field (use null before the review)")
    score = state["score"]
    if score is not None:
        if not isinstance(score, dict):
            raise InputError(f"score: expected object or null, got {type(score).__name__}")
        if score.get("verdict") not in VERDICTS:
            raise InputError(f"score.verdict: unknown value {score.get('verdict')!r}; allowed: {', '.join(VERDICTS)}")
        reasons = score.get("reasons", [])
        if not isinstance(reasons, list) or not all(isinstance(r, str) for r in reasons):
            raise InputError("score.reasons: expected a list of strings")
    open_findings = state.get("open_findings", [])
    if not isinstance(open_findings, list) or not all(isinstance(f, str) for f in open_findings):
        raise InputError("open_findings: expected a list of finding id strings")
    return state


def _result(action: str, current: int, max_rounds: int, verdict: Optional[str],
            open_findings: List[str], reason: str) -> Dict[str, Any]:
    return {"action": action, "round": current, "max_rounds": max_rounds, "verdict": verdict,
            "open_findings": open_findings, "reason": reason}


def decide(state: Dict[str, Any]) -> Dict[str, Any]:
    """Return the next loop step for a validated state. First matching rule wins."""
    current: int = state["round"]
    max_rounds: int = state["max_rounds"]
    open_findings: List[str] = list(state.get("open_findings", []))
    score: Optional[Dict[str, Any]] = state["score"]

    # 1. Gates first: a red gate never reaches review (@B-003-2).
    if state["gate"] == "red":
        if state["fix_attempts"] >= MAX_FIX_ATTEMPTS:
            return _result("stop", current, max_rounds, "FAILED", open_findings,
                           f"make verify is red after {state['fix_attempts']} fix attempts (circuit breaker)")
        return _result("back-to-implementer", current, max_rounds, None, open_findings,
                       "make verify is red; the implementer gets the gate failure, no review")

    # 2. Green gate, round not reviewed yet → fresh reviewer (@B-003-3).
    if score is None:
        return _result("review", current, max_rounds, None, open_findings,
                       f"gates green; start a new reviewer for round {current}/{max_rounds}")

    verdict: str = score["verdict"]
    reasons = "; ".join(score.get("reasons", [])) or verdict
    if verdict == "READY":
        return _result("mark-ready", current, max_rounds, "READY", open_findings, reasons)
    if verdict in ("FAILED", "NEEDS-HUMAN"):
        return _result("stop", current, max_rounds, verdict, open_findings, reasons)
    # verdict == "FIX"
    if current >= max_rounds:  # rounds ran out (@B-003-7)
        return _result("stop", current, max_rounds, "NEEDS-HUMAN", open_findings,
                       f"round {current}/{max_rounds} still has findings to fix: {reasons}")
    return _result("fix", current + 1, max_rounds, "FIX", open_findings, reasons)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Decide the next step of the review loop.")
    parser.add_argument("--state", required=True, help="loop state JSON file")
    args = parser.parse_args(argv)
    try:
        with open(args.state, encoding="utf-8") as handle:
            raw = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"state: cannot read {args.state}: {exc}", file=sys.stderr)
        return 2
    try:
        result = decide(validate(raw))
    except InputError as exc:
        print(f"invalid state: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
