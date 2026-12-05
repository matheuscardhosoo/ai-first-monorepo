#!/usr/bin/env python3
"""
Merge-readiness score for one review round (SPEC-003 sections 2.2 and 2.3).

Usage:
    review-score.py <round.json> [--previous <round.json>] [--verify-failed]

Reads a ReviewRound JSON file and prints a Score JSON object on stdout:
    {"mrs", "risk_band", "threshold", "review_coverage", "verdict", "reasons"}

Exit codes: 0 = score printed (any verdict), 2 = invalid input (the message names the field).
Stdlib only. The script reads files only, never PR text (SPEC-003 2.4, finding T1).
Weights and thresholds are estimates; change them only by ADR (docs/adr/0003-*).
"""

import argparse
import json
import sys
from typing import Any, Dict, List, Optional

# --- Weights and thresholds (ADR 0003) -------------------------------------------------
SEVERITY_WEIGHT: Dict[str, float] = {"blocker": 25, "major": 8, "minor": 2, "nit": 0}
EVIDENCE_WEIGHT: Dict[str, float] = {"verified": 1.0, "traced": 0.7, "suspected": 0.3}
FIX_EFFORTS = ("S", "M", "L")
CATEGORIES = ("correctness", "security", "tests", "scope", "architecture", "reliability", "docs")
STATUSES = ("open", "fixed", "explained", "wont_fix")
BLOCKING_SEVERITIES = ("blocker", "major")

THRESHOLD = {"low": 80, "medium": 85, "high": 90}
LOW_MAX_LINES = 200
LOW_MAX_DOMAINS = 1
HIGH_MIN_LINES = 601  # > 600 changed lines
MIN_REVIEW_COVERAGE = 0.8
# ----------------------------------------------------------------------------------------

FINDING_STRING_FIELDS = ("id", "file", "evidence_ref", "summary", "failure_scenario", "fix")
FINDING_ENUM_FIELDS = {
    "category": CATEGORIES,
    "severity": tuple(SEVERITY_WEIGHT),
    "evidence": tuple(EVIDENCE_WEIGHT),
    "fix_effort": FIX_EFFORTS,
}


class InputError(ValueError):
    """Invalid ReviewRound input; the message names the field."""


def _require(obj: Dict[str, Any], key: str, kind: type, path: str) -> Any:
    if key not in obj:
        raise InputError(f"{path}{key}: missing required field")
    value = obj[key]
    # bool is a subclass of int; reject it where an int is expected.
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
        raise InputError(f"{path}{key}: expected {kind.__name__}, got {type(value).__name__}")
    return value


def _enum(value: Any, allowed: tuple, field: str) -> None:
    if value not in allowed:
        raise InputError(f"{field}: unknown value {value!r}; allowed: {', '.join(allowed)}")


def validate_round(data: Any) -> Dict[str, Any]:
    """Check a ReviewRound against the SPEC-003 2.2 contract. Raises InputError."""
    if not isinstance(data, dict):
        raise InputError("<root>: expected a JSON object")
    _require(data, "round", int, "")
    _require(data, "max_rounds", int, "")
    for i, item in enumerate(_require(data, "coverage", list, "")):
        path = f"coverage[{i}]."
        if not isinstance(item, dict):
            raise InputError(f"coverage[{i}]: expected object")
        _require(item, "item", str, path)
        _require(item, "checked", bool, path)
        _require(item, "evidence", str, path)
    risk = _require(data, "change_risk", dict, "")
    for key in ("lines", "files", "domains"):
        _require(risk, key, int, "change_risk.")
    _require(risk, "sensitive", bool, "change_risk.")
    for i, finding in enumerate(_require(data, "findings", list, "")):
        path = f"findings[{i}]."
        if not isinstance(finding, dict):
            raise InputError(f"findings[{i}]: expected object")
        for key in FINDING_STRING_FIELDS:
            _require(finding, key, str, path)
        _require(finding, "line", int, path)
        for key, allowed in FINDING_ENUM_FIELDS.items():
            _enum(_require(finding, key, str, path), allowed, f"{path}{key}")
        if "status" in finding:
            _enum(finding["status"], STATUSES, f"{path}status")
    return data


def _status(finding: Dict[str, Any]) -> str:
    return str(finding.get("status", "open"))


def _risk_band(change_risk: Dict[str, Any]) -> str:
    if change_risk["sensitive"] or change_risk["lines"] >= HIGH_MIN_LINES:
        return "high"
    if change_risk["lines"] <= LOW_MAX_LINES and change_risk["domains"] <= LOW_MAX_DOMAINS:
        return "low"
    return "medium"


def _reopened(current: List[Dict[str, Any]], previous: Optional[Dict[str, Any]]) -> List[str]:
    """Ids of open findings that a previous round marked fixed (match by id, or by file + category)."""
    if previous is None:
        return []
    fixed = [f for f in previous["findings"] if _status(f) == "fixed"]
    fixed_ids = {f["id"] for f in fixed}
    fixed_keys = {(f["file"], f["category"]) for f in fixed}
    return [
        f["id"]
        for f in current
        if _status(f) == "open" and (f["id"] in fixed_ids or (f["file"], f["category"]) in fixed_keys)
    ]


def score(data: Dict[str, Any], previous: Optional[Dict[str, Any]] = None, verify_failed: bool = False) -> Dict[str, Any]:
    """Compute the Score for a validated ReviewRound. First matching verdict rule wins."""
    reasons: List[str] = []
    open_findings = [f for f in data["findings"] if _status(f) == "open"]
    counted = [f for f in open_findings if f["evidence"] != "suspected"]
    blocking = [f for f in counted if f["severity"] in BLOCKING_SEVERITIES]

    for f in open_findings:
        if f["evidence"] == "suspected" and f["severity"] in BLOCKING_SEVERITIES:
            reasons.append(f"question: {f['id']} is a suspected {f['severity']} ({f['file']}:{f['line']}); "
                           "it does not block, the maintainer decides")

    risk = sum(SEVERITY_WEIGHT[f["severity"]] * EVIDENCE_WEIGHT[f["evidence"]] for f in counted)
    mrs = round(max(0.0, 100.0 - risk), 1)

    coverage = data["coverage"]
    review_coverage = round(sum(1 for c in coverage if c["checked"]) / len(coverage), 2) if coverage else 0.0

    band = _risk_band(data["change_risk"])
    threshold = THRESHOLD[band]
    if band == "high":
        reasons.append("high change risk: run review-panel with mode code")

    reopened = _reopened(open_findings, previous)
    effort_l = [f["id"] for f in blocking if f["fix_effort"] == "L"]
    last_round = data["round"] >= data["max_rounds"]

    if verify_failed:
        verdict = "FAILED"
        reasons.insert(0, "make verify is red after the circuit breaker")
    elif review_coverage < MIN_REVIEW_COVERAGE or effort_l or (last_round and blocking) or reopened:
        verdict = "NEEDS-HUMAN"
        if review_coverage < MIN_REVIEW_COVERAGE:
            reasons.insert(0, f"review coverage {review_coverage} < {MIN_REVIEW_COVERAGE}")
        if effort_l:
            reasons.insert(0, f"blocking finding needs effort L (outside the loop): {', '.join(effort_l)}")
        if last_round and blocking:
            reasons.insert(0, f"round {data['round']}/{data['max_rounds']} with blocking findings open")
        if reopened:
            reasons.insert(0, f"finding fixed in an earlier round is open again: {', '.join(reopened)}")
    elif blocking:
        verdict = "FIX"
        reasons.insert(0, f"open blocker/major: {', '.join(f['id'] for f in blocking)}")
    elif mrs >= threshold:
        verdict = "READY"
        reasons.insert(0, f"MRS {mrs} >= threshold {threshold} ({band} risk)")
    else:
        verdict = "FIX"
        reasons.insert(0, f"MRS {mrs} < threshold {threshold} ({band} risk)")

    return {
        "mrs": mrs,
        "risk_band": band,
        "threshold": threshold,
        "review_coverage": review_coverage,
        "verdict": verdict,
        "reasons": reasons,
    }


def _load(path: str, label: str) -> Dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except OSError as exc:
        raise InputError(f"{label}: cannot read {path}: {exc.strerror}") from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"{label}: invalid JSON in {path}: {exc.msg} (line {exc.lineno})") from exc
    try:
        return validate_round(data)
    except InputError as exc:
        raise InputError(f"{label}: {exc}") from exc


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Merge-readiness score for one review round (SPEC-003 2.3).")
    parser.add_argument("findings", help="ReviewRound JSON file")
    parser.add_argument("--previous", help="ReviewRound JSON file of the previous round")
    parser.add_argument("--verify-failed", action="store_true",
                        help="make verify is red after the circuit breaker (verdict FAILED)")
    args = parser.parse_args(argv)
    try:
        current = _load(args.findings, "findings")
        previous = _load(args.previous, "previous") if args.previous else None
    except InputError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(score(current, previous=previous, verify_failed=args.verify_failed), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
