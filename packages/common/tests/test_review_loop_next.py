"""Tests for .ai/scripts/review-loop-next.py (stdlib unittest only).

Behaviors @B-003-2, @B-003-3, @B-003-7; loop rules from SPEC-003 section 2.4.
"""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "review-loop-next.py")
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def _load_module():
    spec = importlib.util.spec_from_file_location("review_loop_next", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


review_loop_next = _load_module()


def _fixture(name: str) -> dict:
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as handle:
        return json.load(handle)


def _run(state: dict) -> tuple:
    """Run main() on a temp state file; return (exit code, stdout, stderr)."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
        json.dump(state, handle)
        path = handle.name
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = review_loop_next.main(["--state", path])
    finally:
        os.unlink(path)
    return code, out.getvalue(), err.getvalue()


def _next(name: str) -> dict:
    code, out, err = _run(_fixture(name))
    assert code == 0, err
    return json.loads(out)


class LoopNextTest(unittest.TestCase):
    def test_b003_2_gate_red_goes_back_to_implementer(self) -> None:
        result = _next("loop-gate-red.json")
        self.assertEqual(result["action"], "back-to-implementer")
        self.assertNotEqual(result["action"], "review")

    def test_gate_red_ignores_a_stale_score(self) -> None:
        state = _fixture("loop-ready.json")
        state["gate"] = "red"
        self.assertEqual(_run(state)[0], 0)
        self.assertEqual(json.loads(_run(state)[1])["action"], "back-to-implementer")

    def test_gate_red_after_breaker_stops_failed(self) -> None:
        result = _next("loop-gate-red-breaker.json")
        self.assertEqual(result["action"], "stop")
        self.assertEqual(result["verdict"], "FAILED")

    def test_b003_3_gate_green_round1_requests_review(self) -> None:
        result = _next("loop-round1-review.json")
        self.assertEqual(result["action"], "review")
        self.assertEqual(result["round"], 1)
        self.assertEqual(result["max_rounds"], 3)

    def test_fix_before_last_round_fixes(self) -> None:
        result = _next("loop-round2-fix.json")
        self.assertEqual(result["action"], "fix")
        self.assertEqual(result["round"], 3)
        self.assertEqual(result["open_findings"], ["pkg/a.py:wrong-result:1a2b3c"])

    def test_b003_7_fix_at_last_round_stops_needs_human(self) -> None:
        result = _next("loop-round3-fix.json")
        self.assertEqual(result["action"], "stop")
        self.assertEqual(result["verdict"], "NEEDS-HUMAN")
        self.assertEqual(result["open_findings"], ["pkg/a.py:wrong-result:1a2b3c"])

    def test_ready_marks_ready(self) -> None:
        result = _next("loop-ready.json")
        self.assertEqual(result["action"], "mark-ready")
        self.assertEqual(result["verdict"], "READY")

    def test_needs_human_stops(self) -> None:
        result = _next("loop-needs-human.json")
        self.assertEqual(result["action"], "stop")
        self.assertEqual(result["verdict"], "NEEDS-HUMAN")
        self.assertEqual(result["open_findings"], ["pkg/a.py:design:9f9f9f"])

    def test_failed_score_stops_failed(self) -> None:
        state = _fixture("loop-ready.json")
        state["score"]["verdict"] = "FAILED"
        result = json.loads(_run(state)[1])
        self.assertEqual(result["action"], "stop")
        self.assertEqual(result["verdict"], "FAILED")

    def test_every_result_has_a_reason(self) -> None:
        for name in sorted(os.listdir(FIXTURES)):
            if name.startswith("loop-"):
                self.assertTrue(_next(name)["reason"], name)

    def test_unknown_gate_exits_2(self) -> None:
        state = _fixture("loop-gate-red.json")
        state["gate"] = "maybe"
        code, out, err = _run(state)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("gate", err)

    def test_unknown_verdict_exits_2(self) -> None:
        state = _fixture("loop-ready.json")
        state["score"]["verdict"] = "SHIP-IT"
        code, _, err = _run(state)
        self.assertEqual(code, 2)
        self.assertIn("score.verdict", err)

    def test_round_above_max_exits_2(self) -> None:
        state = _fixture("loop-round1-review.json")
        state["round"] = 4
        code, _, err = _run(state)
        self.assertEqual(code, 2)
        self.assertIn("round", err)

    def test_missing_field_exits_2(self) -> None:
        state = _fixture("loop-round1-review.json")
        del state["fix_attempts"]
        code, _, err = _run(state)
        self.assertEqual(code, 2)
        self.assertIn("fix_attempts", err)


if __name__ == "__main__":
    unittest.main()
