"""Tests for .ai/scripts/review-score.py (stdlib unittest only).

Behaviors @B-003-4, @B-003-5, @B-003-6, @B-003-8, @B-003-9; rules from SPEC-003 section 2.3.
"""

import contextlib
import copy
import importlib.util
import io
import json
import os
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "review-score.py")
FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "round-example.json")


def _load_module():
    spec = importlib.util.spec_from_file_location("review_score", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


review_score = _load_module()


def _coverage(checked: int = 10, total: int = 10) -> list:
    return [{"item": f"item {i}", "checked": i < checked, "evidence": "e"} for i in range(total)]


def _finding(fid: str, severity: str = "minor", evidence: str = "verified", effort: str = "S", status: str = "open",
             file: str = "pkg/a.py", category: str = "correctness") -> dict:
    return {
        "id": fid, "file": file, "line": 1, "category": category, "severity": severity,
        "evidence": evidence, "evidence_ref": "ref", "fix_effort": effort,
        "summary": "s", "failure_scenario": "f", "fix": "x", "status": status,
    }


def _round(findings: list, round_no: int = 1, max_rounds: int = 3, coverage=None, lines: int = 50,
           domains: int = 1, sensitive: bool = False) -> dict:
    return {
        "round": round_no, "max_rounds": max_rounds,
        "coverage": _coverage() if coverage is None else coverage,
        "change_risk": {"lines": lines, "files": 2, "domains": domains, "sensitive": sensitive},
        "findings": findings,
    }


class ScoreTest(unittest.TestCase):
    def score(self, data, previous=None, verify_failed=False):
        return review_score.score(data, previous=previous, verify_failed=verify_failed)

    def test_worked_example_fixture(self):
        with open(FIXTURE, encoding="utf-8") as fh:
            result = self.score(json.load(fh))
        self.assertEqual(result["mrs"], 90.4)
        self.assertEqual(result["verdict"], "FIX")
        self.assertEqual(result["risk_band"], "low")
        self.assertEqual(result["threshold"], 80)
        self.assertEqual(result["review_coverage"], 1.0)

    def test_worked_example_after_fix_is_ready(self):
        with open(FIXTURE, encoding="utf-8") as fh:
            data = json.load(fh)
        data["findings"][0]["status"] = "fixed"
        result = self.score(data)
        self.assertEqual(result["mrs"], 96.0)
        self.assertEqual(result["verdict"], "READY")

    def test_b003_4_verified_blocker_is_fix(self):
        result = self.score(_round([_finding("F1", "blocker", "verified")]))
        self.assertEqual(result["verdict"], "FIX")
        self.assertEqual(result["mrs"], 75.0)

    def test_b003_5_only_minors_is_ready(self):
        result = self.score(_round([_finding("F1"), _finding("F2")], round_no=2))
        self.assertEqual(result["mrs"], 96.0)
        self.assertEqual(result["verdict"], "READY")

    def test_b003_6_suspected_blocker_does_not_block(self):
        result = self.score(_round([_finding("F1", "blocker", "suspected")]))
        self.assertEqual(result["mrs"], 100.0)
        self.assertEqual(result["verdict"], "READY")
        self.assertTrue(any(r.startswith("question:") and "F1" in r for r in result["reasons"]))

    def test_b003_6_suspected_effort_l_blocker_does_not_need_human(self):
        result = self.score(_round([_finding("F1", "blocker", "suspected", effort="L")]))
        self.assertEqual(result["verdict"], "READY")

    def test_b003_8_fixed_finding_reopened_by_id(self):
        previous = _round([_finding("F1", "major", "traced", status="fixed")])
        current = _round([_finding("F1", "major", "traced", status="open")], round_no=2)
        result = self.score(current, previous=previous)
        self.assertEqual(result["verdict"], "NEEDS-HUMAN")
        self.assertTrue(any("F1" in r for r in result["reasons"]))

    def test_b003_8_fixed_finding_reopened_by_file_and_category(self):
        previous = _round([_finding("F1", "minor", status="fixed", file="pkg/x.py", category="tests")])
        current = _round([_finding("F9", "minor", status="open", file="pkg/x.py", category="tests")], round_no=2)
        self.assertEqual(self.score(current, previous=previous)["verdict"], "NEEDS-HUMAN")

    def test_b003_8_no_previous_fixed_is_not_reopen(self):
        previous = _round([_finding("F1", "minor", status="explained")])
        current = _round([_finding("F1", "minor")], round_no=2)
        self.assertEqual(self.score(current, previous=previous)["verdict"], "READY")

    def test_b003_9_effort_l_blocker_needs_human(self):
        result = self.score(_round([_finding("F1", "blocker", "verified", effort="L")]))
        self.assertEqual(result["verdict"], "NEEDS-HUMAN")

    def test_rule1_verify_failed(self):
        result = self.score(_round([]), verify_failed=True)
        self.assertEqual(result["verdict"], "FAILED")

    def test_rule2_low_coverage(self):
        result = self.score(_round([], coverage=_coverage(checked=7, total=10)))
        self.assertEqual(result["review_coverage"], 0.7)
        self.assertEqual(result["verdict"], "NEEDS-HUMAN")

    def test_rule2_coverage_at_threshold_passes(self):
        self.assertEqual(self.score(_round([], coverage=_coverage(checked=8, total=10)))["verdict"], "READY")

    def test_rule2_empty_coverage_needs_human(self):
        self.assertEqual(self.score(_round([], coverage=[]))["verdict"], "NEEDS-HUMAN")

    def test_rule2_last_round_with_blocking_findings(self):
        result = self.score(_round([_finding("F1", "major", "traced")], round_no=3, max_rounds=3))
        self.assertEqual(result["verdict"], "NEEDS-HUMAN")

    def test_rule3_closed_findings_do_not_count(self):
        result = self.score(_round([_finding("F1", "blocker", "verified", status="fixed"),
                                    _finding("F2", "major", "traced", status="wont_fix")]))
        self.assertEqual(result["mrs"], 100.0)
        self.assertEqual(result["verdict"], "READY")

    def test_rule4_below_threshold_is_fix(self):
        minors = [_finding(f"F{i}") for i in range(11)]  # 11 x 2 = 22 -> MRS 78 < 80
        result = self.score(_round(minors))
        self.assertEqual(result["mrs"], 78.0)
        self.assertEqual(result["verdict"], "FIX")

    def test_band_low(self):
        result = self.score(_round([], lines=200, domains=1))
        self.assertEqual((result["risk_band"], result["threshold"]), ("low", 80))

    def test_band_medium_by_lines(self):
        result = self.score(_round([], lines=201, domains=1))
        self.assertEqual((result["risk_band"], result["threshold"]), ("medium", 85))

    def test_band_medium_by_domains(self):
        result = self.score(_round([], lines=10, domains=2))
        self.assertEqual((result["risk_band"], result["threshold"]), ("medium", 85))

    def test_band_high_by_sensitive(self):
        result = self.score(_round([], lines=10, sensitive=True))
        self.assertEqual((result["risk_band"], result["threshold"]), ("high", 90))
        self.assertTrue(any("review-panel" in r for r in result["reasons"]))

    def test_band_high_by_size(self):
        result = self.score(_round([], lines=601))
        self.assertEqual((result["risk_band"], result["threshold"]), ("high", 90))

    def test_high_band_threshold_blocks_ready(self):
        minors = [_finding(f"F{i}") for i in range(6)]  # MRS 88: READY on medium, FIX on high
        self.assertEqual(self.score(_round(minors, lines=300))["verdict"], "READY")
        self.assertEqual(self.score(_round(minors, lines=300, sensitive=True))["verdict"], "FIX")


class ValidationTest(unittest.TestCase):
    def run_main(self, data, previous=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "round.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
            argv = [path]
            if previous is not None:
                prev_path = os.path.join(tmp, "prev.json")
                with open(prev_path, "w", encoding="utf-8") as fh:
                    json.dump(previous, fh)
                argv += ["--previous", prev_path]
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = review_score.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_unknown_severity_exits_2_naming_field(self):
        data = _round([_finding("F1", severity="critical")])
        code, _, err = self.run_main(data)
        self.assertEqual(code, 2)
        self.assertIn("findings[0].severity", err)

    def test_unknown_evidence_exits_2(self):
        code, _, err = self.run_main(_round([_finding("F1", evidence="likely")]))
        self.assertEqual(code, 2)
        self.assertIn("findings[0].evidence", err)

    def test_unknown_status_exits_2(self):
        code, _, err = self.run_main(_round([_finding("F1", status="done")]))
        self.assertEqual(code, 2)
        self.assertIn("findings[0].status", err)

    def test_missing_field_exits_2(self):
        data = _round([_finding("F1")])
        del data["findings"][0]["fix_effort"]
        code, _, err = self.run_main(data)
        self.assertEqual(code, 2)
        self.assertIn("findings[0].fix_effort", err)

    def test_bad_previous_exits_2(self):
        previous = _round([_finding("F1", category="style")])
        code, _, err = self.run_main(_round([]), previous=previous)
        self.assertEqual(code, 2)
        self.assertIn("previous", err)
        self.assertIn("findings[0].category", err)

    def test_wrong_type_exits_2(self):
        data = _round([])
        data["change_risk"]["sensitive"] = "no"
        code, _, err = self.run_main(data)
        self.assertEqual(code, 2)
        self.assertIn("change_risk.sensitive", err)

    def test_valid_round_prints_score_json(self):
        with open(FIXTURE, encoding="utf-8") as fh:
            data = json.load(fh)
        original = copy.deepcopy(data)
        code, out, _ = self.run_main(data)
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual(set(result), {"mrs", "risk_band", "threshold", "review_coverage", "verdict", "reasons"})
        self.assertEqual(result["mrs"], 90.4)
        self.assertEqual(data, original)


if __name__ == "__main__":
    unittest.main()
