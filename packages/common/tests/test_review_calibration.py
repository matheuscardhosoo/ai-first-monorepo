"""Tests for .ai/scripts/review-calibration.py (stdlib unittest only, no network).

SPEC-003 section 2.6 and slice S6 (AIF-32). GitHub reads are injected through a fake reader.
"""

import importlib.util
import os
import tempfile
import unittest
from typing import Any, Dict, List, Optional

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, ".ai", "scripts", "review-calibration.py")

MAINTAINER = "maintainer"
HEADER = "🤖 Agent review · round {n}/3"


def _load_module():
    spec = importlib.util.spec_from_file_location("review_calibration", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


rc = _load_module()


class FakePR:
    """One merged PR with its reviews, comments, reactions and reviews.json findings."""

    def __init__(self, number: int, created_at: str = "2026-12-01T00:00:00Z",
                 ready_at: Optional[str] = "2026-12-01T10:00:00Z", merged_at: str = "2026-12-02T00:00:00Z"):
        self.number = number
        self.created_at = created_at
        self.ready_at = ready_at
        self.merged_at = merged_at
        self.reviews: List[Dict[str, Any]] = []
        self.review_comments: List[Dict[str, Any]] = []
        self.issue_comments: List[Dict[str, Any]] = []
        self.reactions: Dict[int, List[Dict[str, Any]]] = {}
        self.findings: Dict[str, Dict[str, str]] = {}
        self._next_id = number * 1000

    def _id(self) -> int:
        self._next_id += 1
        return self._next_id

    def agent_review(self, round_no: int, at: str = "2026-12-01T05:00:00Z") -> int:
        rid = self._id()
        self.reviews.append({"id": rid, "body": HEADER.format(n=round_no) + "\n\nVerdict: FIX",
                             "user": {"login": MAINTAINER}, "submitted_at": at})
        return rid

    def finding(self, review_id: int, fid: str, category: str = "correctness", evidence: str = "verified",
                reaction: Optional[str] = None, reactor: str = MAINTAINER) -> int:
        cid = self._id()
        self.findings[fid] = {"category": category, "evidence": evidence}
        self.review_comments.append({
            "id": cid, "pull_request_review_id": review_id, "user": {"login": MAINTAINER},
            "created_at": "2026-12-01T05:00:00Z", "body": f"`{fid}` — something is wrong.\n\n👍 useful / 👎 not useful",
        })
        self.reactions[cid] = [{"content": reaction, "user": {"login": reactor}}] if reaction else []
        return cid

    def human_comment(self, body: str, at: str, inline: bool = False, user: str = MAINTAINER,
                      in_reply_to: Optional[int] = None) -> None:
        if inline:
            item: Dict[str, Any] = {"id": self._id(), "pull_request_review_id": self._id(), "user": {"login": user},
                                    "created_at": at, "body": body}
            if in_reply_to is not None:
                item["in_reply_to_id"] = in_reply_to
            self.review_comments.append(item)
        else:
            self.issue_comments.append({"id": self._id(), "user": {"login": user}, "created_at": at, "body": body})


class FakeReader:
    def __init__(self, prs: List[FakePR]):
        self.prs = {p.number: p for p in prs}

    def merged_prs(self, since: Optional[str]) -> List[Dict[str, Any]]:
        out = []
        for p in self.prs.values():
            if since is None or p.merged_at[:10] >= since:
                out.append({"number": p.number, "created_at": p.created_at, "merged_at": p.merged_at})
        return out

    def reviews(self, number: int) -> List[Dict[str, Any]]:
        return self.prs[number].reviews

    def review_comments(self, number: int) -> List[Dict[str, Any]]:
        return self.prs[number].review_comments

    def issue_comments(self, number: int) -> List[Dict[str, Any]]:
        return self.prs[number].issue_comments

    def reactions(self, comment_id: int) -> List[Dict[str, Any]]:
        for p in self.prs.values():
            if comment_id in p.reactions:
                return p.reactions[comment_id]
        return []

    def ready_at(self, number: int) -> Optional[str]:
        return self.prs[number].ready_at

    def findings(self, number: int) -> Dict[str, Dict[str, str]]:
        return self.prs[number].findings


def _collect(prs: List[FakePR], since: Optional[str] = None):
    return rc.collect(FakeReader(prs), maintainer=MAINTAINER, since=since)


class ReactionTests(unittest.TestCase):
    def test_reactions_mark_useful_and_not_useful(self) -> None:
        pr = FakePR(1)
        r = pr.agent_review(1)
        pr.finding(r, "a.py:x:1", reaction="+1")
        pr.finding(r, "a.py:y:2", reaction="-1")
        report = _collect([pr])
        row = report.by_category["correctness"]
        self.assertEqual((row.useful, row.not_useful), (1, 1))
        self.assertEqual(report.unmarked, 0)

    def test_reaction_from_someone_else_does_not_mark(self) -> None:
        pr = FakePR(1)
        r = pr.agent_review(1)
        pr.finding(r, "a.py:x:1", reaction="-1", reactor="stranger")
        report = _collect([pr])
        self.assertEqual(report.unmarked, 1)
        self.assertNotIn("correctness", report.by_category)

    def test_unmarked_findings_are_counted_and_excluded(self) -> None:
        pr = FakePR(1)
        r = pr.agent_review(1)
        pr.finding(r, "a.py:x:1", reaction="+1")
        pr.finding(r, "a.py:u:1", category="security")
        pr.finding(r, "a.py:u:2", category="security")
        report = _collect([pr])
        self.assertEqual(report.unmarked, 2)
        self.assertNotIn("security", report.by_category)
        self.assertEqual(report.by_category["correctness"].marked, 1)
        text = rc.render(report, "2026-12-04", since=None)
        self.assertIn("2 unmarked", text)

    def test_correctness_25_percent_is_flagged(self) -> None:
        pr = FakePR(1)
        r = pr.agent_review(1)
        for i, reaction in enumerate(["-1", "+1", "+1", "+1"]):
            pr.finding(r, f"a.py:c:{i}", reaction=reaction)
        report = _collect([pr])
        row = report.by_category["correctness"]
        self.assertEqual(row.marked, 4)
        self.assertAlmostEqual(row.rate, 0.25)
        self.assertEqual(report.flagged, ["correctness"])
        text = rc.render(report, "2026-12-04", since=None)
        self.assertIn("| correctness | 4 | 3 | 1 | 25% | yes |", text)

    def test_flag_threshold_is_strictly_above_20(self) -> None:
        pr = FakePR(1)
        r = pr.agent_review(1)
        for i, reaction in enumerate(["-1", "+1", "+1", "+1", "+1"]):
            pr.finding(r, f"a.py:c:{i}", reaction=reaction)
        report = _collect([pr])
        self.assertAlmostEqual(report.by_category["correctness"].rate, 0.20)
        self.assertEqual(report.flagged, [])

    def test_rates_grouped_by_evidence(self) -> None:
        pr = FakePR(1)
        r = pr.agent_review(1)
        pr.finding(r, "a.py:s:1", evidence="suspected", category="tests", reaction="-1")
        pr.finding(r, "a.py:v:1", evidence="verified", category="tests", reaction="+1")
        report = _collect([pr])
        self.assertEqual(report.by_evidence["suspected"].not_useful, 1)
        self.assertEqual(report.by_evidence["verified"].useful, 1)
        self.assertEqual(report.by_category["tests"].marked, 2)

    def test_finding_missing_from_reviews_file_is_unknown(self) -> None:
        pr = FakePR(1)
        r = pr.agent_review(1)
        cid = pr.finding(r, "a.py:x:1", reaction="-1")
        del pr.findings["a.py:x:1"]
        self.assertTrue(cid)
        report = _collect([pr])
        self.assertIn("unknown", report.by_category)


class EscapedTests(unittest.TestCase):
    def test_escaped_finding_after_ready(self) -> None:
        pr = FakePR(1, ready_at="2026-12-01T10:00:00Z")
        pr.human_comment("This breaks on empty input.", at="2026-12-01T12:00:00Z")
        report = _collect([pr])
        self.assertEqual(len(report.escaped), 1)
        self.assertEqual(report.escaped[0].pr, 1)

    def test_comment_before_ready_is_not_escaped(self) -> None:
        pr = FakePR(1, ready_at="2026-12-01T10:00:00Z")
        pr.human_comment("Early thought.", at="2026-12-01T09:00:00Z")
        self.assertEqual(_collect([pr]).escaped, [])

    def test_agent_review_header_is_not_escaped(self) -> None:
        pr = FakePR(1, ready_at="2026-12-01T10:00:00Z")
        pr.agent_review(2, at="2026-12-01T11:00:00Z")
        pr.human_comment(HEADER.format(n=2) + " extra", at="2026-12-01T11:00:00Z")
        self.assertEqual(_collect([pr]).escaped, [])

    def test_inline_comment_from_maintainer_after_ready_is_escaped(self) -> None:
        pr = FakePR(1, ready_at="2026-12-01T10:00:00Z")
        pr.human_comment("Off by one here.", at="2026-12-01T12:00:00Z", inline=True)
        self.assertEqual(len(_collect([pr]).escaped), 1)

    def test_reply_and_other_users_are_not_escaped(self) -> None:
        pr = FakePR(1, ready_at="2026-12-01T10:00:00Z")
        pr.human_comment("fixed in abc123", at="2026-12-01T12:00:00Z", inline=True, in_reply_to=5)
        pr.human_comment("Looks good", at="2026-12-01T12:00:00Z", user="bot[bot]")
        self.assertEqual(_collect([pr]).escaped, [])

    def test_escaped_split_by_loop_and_pre_loop_prs(self) -> None:
        loop = FakePR(1, ready_at="2026-12-01T10:00:00Z")
        loop.agent_review(1)
        loop.human_comment("Missed a case.", at="2026-12-01T12:00:00Z")
        pre = FakePR(2, ready_at="2026-12-01T10:00:00Z")
        pre.human_comment("Ready for human review.", at="2026-12-01T12:00:00Z")
        report = _collect([loop, pre])
        self.assertEqual([(e.pr, e.loop) for e in report.escaped], [(1, True), (2, False)])
        text = rc.render(report, "2026-12-04", since=None)
        self.assertIn("2 escaped findings (1 on PRs with an agent review loop, 1 on PRs without one)", text)

    def test_never_draft_pr_is_ready_at_creation(self) -> None:
        pr = FakePR(1, created_at="2026-12-01T00:00:00Z", ready_at=None)
        pr.human_comment("Bug.", at="2026-12-01T01:00:00Z")
        self.assertEqual(len(_collect([pr]).escaped), 1)


class RoundsTests(unittest.TestCase):
    def test_rounds_per_pr_from_headers(self) -> None:
        a = FakePR(1)
        a.agent_review(1)
        a.agent_review(2)
        b = FakePR(2)
        c = FakePR(3)
        c.agent_review(1)
        report = _collect([a, b, c])
        self.assertEqual(report.rounds, {1: 2, 2: 0, 3: 1})

    def test_human_review_is_not_a_round(self) -> None:
        a = FakePR(1)
        a.reviews.append({"id": 9, "body": "LGTM", "user": {"login": MAINTAINER}, "submitted_at": "2026-12-01T05:00:00Z"})
        self.assertEqual(_collect([a]).rounds, {1: 0})

    def test_since_filters_prs(self) -> None:
        a = FakePR(1, merged_at="2026-11-01T00:00:00Z")
        b = FakePR(2, merged_at="2026-12-03T00:00:00Z")
        self.assertEqual(sorted(_collect([a, b], since="2026-12-01").rounds), [2])


class ReportTests(unittest.TestCase):
    def test_render_has_summary_then_tables(self) -> None:
        pr = FakePR(7)
        r = pr.agent_review(1)
        pr.finding(r, "a.py:x:1", reaction="-1")
        text = rc.render(_collect([pr]), "2026-12-04", since=None)
        self.assertTrue(text.startswith("# "))
        for heading in ("## Summary", "## Per category", "## Per evidence level", "## Escaped findings",
                        "## Rounds per PR", "## Flagged categories"):
            self.assertIn(heading, text)
        self.assertLess(text.index("## Summary"), text.index("## Per category"))

    def test_empty_report_renders(self) -> None:
        text = rc.render(_collect([]), "2026-12-04", since=None)
        self.assertIn("0 merged PRs", text)
        self.assertIn("0 unmarked", text)

    def test_write_report_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = rc.write_report("hello\n", tmp, "2026-12-04")
            self.assertEqual(os.path.basename(path), "EVAL-2026-12-04-review-loop.md")
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "hello\n")

    def test_leading_finding_id_parsing(self) -> None:
        self.assertEqual(rc.leading_token("`pkg/a.py:x:1` — text"), "pkg/a.py:x:1")
        self.assertEqual(rc.leading_token("**pkg/a.py:x:1**: text"), "pkg/a.py:x:1")
        self.assertEqual(rc.leading_token("   "), "")


if __name__ == "__main__":
    unittest.main()
