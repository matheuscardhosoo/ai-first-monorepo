import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

# Ensure package paths are present
current_dir = os.path.dirname(os.path.abspath(__file__))
pkg_root = os.path.dirname(current_dir)
repo_root = os.path.dirname(os.path.dirname(pkg_root))

if pkg_root not in sys.path:
    sys.path.insert(0, pkg_root)

context_router_path = os.path.join(repo_root, "packages", "context-router")
if context_router_path not in sys.path:
    sys.path.insert(0, context_router_path)

with open(os.path.join(repo_root, ".ai", "template-sync", "project.json"), encoding="utf-8") as _handle:
    IN_PRODUCT = json.load(_handle)["template"] is not None

from agent_evals.datasets import BENCHMARK_INTENTS, load_benchmark  # noqa: E402
from agent_evals.metrics import (  # noqa: E402
    NO_MATCH_SCORE,
    calculate_eval_metrics,
    rank_of_expected,
)
from agent_evals.benchmark import run_ab_benchmark  # noqa: E402
from agent_evals.gatekeeper import (  # noqa: E402
    DEFAULT_THRESHOLD,
    RetrievalGatekeeperValidator,
    accept,
    build_golden,
    find_regressions,
    run_gatekeeper,
)
from agent_evals.runner import render_markdown_report  # noqa: E402


def _rec(expected, acceptable, primary, matched, best, raw_tok=1000, router_tok=200):
    return {
        "category": "Keyword",
        "expected_domain": expected,
        "acceptable_domains": acceptable,
        "router": {
            "primary_domain": primary,
            "matched_domains": matched,
            "best_score": best,
            "context_tokens": router_tok,
            "duration_ms": 5.0,
        },
        "raw": {"context_tokens": raw_tok, "duration_ms": 25.0},
    }


class TestAgentEvals(unittest.TestCase):
    def setUp(self):
        self.repo_root = repo_root

    def test_benchmark_reads_shared_and_product_questions(self):
        """The dataset is the shared questions plus the product questions, sorted by id."""
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".ai", "template-sync"))
            os.makedirs(os.path.join(tmp, "packages", "agent-evals"))

            def write(rel, ids, domain):
                items = [{"item_id": i, "intent": "q " + i, "expected_domain": domain,
                          "acceptable_domains": [domain] if domain else [], "category": "Keyword",
                          "description": "d"} for i in ids]
                with open(os.path.join(tmp, rel), "w", encoding="utf-8") as handle:
                    json.dump(items, handle)

            write(".ai/template-sync/evals-shared.json", ["INTENT-002", "INTENT-009"], "packages/common")
            write("packages/agent-evals/datasets-product.json", ["INTENT-001"], None)
            items = load_benchmark(tmp)
        self.assertEqual([i.item_id for i in items], ["INTENT-001", "INTENT-002", "INTENT-009"])
        self.assertIsNone(items[0].expected_domain)
        self.assertEqual(items[1].acceptable_domains, ["packages/common"])

    def test_duplicate_id_across_files_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".ai", "template-sync"))
            os.makedirs(os.path.join(tmp, "packages", "agent-evals"))
            item = [{"item_id": "INTENT-001", "intent": "q", "expected_domain": None, "acceptable_domains": [],
                     "category": "Negative", "description": "d"}]
            for rel in (".ai/template-sync/evals-shared.json", "packages/agent-evals/datasets-product.json"):
                with open(os.path.join(tmp, rel), "w", encoding="utf-8") as handle:
                    json.dump(item, handle)
            with self.assertRaises(ValueError):
                load_benchmark(tmp)

    @unittest.skipIf(IN_PRODUCT, "the full dataset with the example domains exists in the template only")
    def test_benchmark_dataset_integrity(self):
        """Dataset has >= 32 intents, the original 8 IDs, and the four new categories."""
        self.assertGreaterEqual(len(BENCHMARK_INTENTS), 32)
        ids = [i.item_id for i in BENCHMARK_INTENTS]
        self.assertEqual(len(ids), len(set(ids)))
        for n in range(1, 9):
            self.assertIn(f"INTENT-{n:03d}", ids)
        counts = {}
        for item in BENCHMARK_INTENTS:
            counts[item.category] = counts.get(item.category, 0) + 1
        self.assertGreaterEqual(counts["Paraphrase"], 8)
        self.assertGreaterEqual(counts["Cross-domain"], 8)
        self.assertGreaterEqual(counts["Governance"], 4)
        self.assertGreaterEqual(counts["Negative"], 4)
        for item in BENCHMARK_INTENTS:
            if item.category == "Negative":
                self.assertIsNone(item.expected_domain)
            if item.category == "Cross-domain":
                self.assertEqual(len(item.acceptable_domains), 2)
            if item.category == "Governance":
                self.assertEqual(item.expected_domain, "root")

    def test_rank_of_expected(self):
        self.assertEqual(rank_of_expected("a", ["a"], ["b", "a"]), 2)
        self.assertEqual(rank_of_expected("a", ["a", "b"], ["c", "b"]), 2)
        self.assertIsNone(rank_of_expected("a", ["a"], ["b", "c"]))
        self.assertIsNone(rank_of_expected(None, [], ["b"]))

    def test_metrics_calculation_math(self):
        """Top-1, top-3, MRR, no-match accuracy and per-category rows."""
        records = [
            _rec("packages/auth", ["packages/auth"], "packages/auth", ["packages/auth", "root"], 0.5),
            _rec("packages/database", ["packages/database"], "root", ["root", "packages/database"], 0.5),
            _rec("packages/common", ["packages/common"], "root", ["root", "apps/web"], 0.5),
            _rec(None, [], "root", ["root"], NO_MATCH_SCORE - 0.01),
            _rec(None, [], "root", ["root"], NO_MATCH_SCORE + 0.01),
        ]
        records[3]["category"] = "Negative"
        records[4]["category"] = "Negative"
        s = calculate_eval_metrics(records, accuracy_threshold=0.5)
        self.assertEqual(s.total_queries, 5)
        self.assertEqual(s.positive_queries, 3)
        self.assertEqual(s.negative_queries, 2)
        self.assertAlmostEqual(s.top1_accuracy_pct, 100.0 / 3, places=1)
        self.assertAlmostEqual(s.top_k_accuracy_pct, 200.0 / 3, places=1)
        self.assertAlmostEqual(s.mrr, (1 + 0.5 + 0) / 3, places=3)
        self.assertEqual(s.no_match_accuracy_pct, 50.0)
        self.assertEqual(s.per_category["Negative"]["accuracy_pct"], 50.0)
        self.assertEqual(s.per_category["Keyword"]["count"], 3)
        self.assertAlmostEqual(s.avg_raw_tokens, 1000.0)
        self.assertAlmostEqual(s.tokens_saved_per_query, 800.0)

    def test_removed_fields_absent(self):
        """Assumption-based KPIs are gone from the summary and the report."""
        s = calculate_eval_metrics([_rec("a", ["a"], "a", ["a"], 0.5)])
        d = s.to_dict()
        removed = ["_".join(["dollars", "saved", "per", "1k", "queries"]), "_".join(["hours", "saved", "per", "sprint"])]
        for name in removed:
            self.assertNotIn(name, d)
            self.assertFalse(hasattr(s, name))
        self.assertIn("tokens_saved_per_query", d)

    def test_full_ab_benchmark_execution(self):
        """Run a subset and check the report content."""
        subset = BENCHMARK_INTENTS[:3]
        result = run_ab_benchmark(repo_root=self.repo_root, items=subset, accuracy_threshold=0.90)
        self.assertEqual(len(result.records), 3)
        self.assertGreaterEqual(result.summary.top1_accuracy_pct, 90.0)
        self.assertGreater(result.summary.token_reduction_rate_pct, 50.0)
        report = render_markdown_report(result)
        self.assertIn("# AI Context Router A/B Performance Evaluation Report", report)
        self.assertIn("simulated raw traversal", report.lower())
        self.assertIn("MRR", report)
        self.assertIn("No-match accuracy", report)
        self.assertNotIn(" ".join(["Dollar", "Savings"]), report)
        self.assertNotIn(" ".join(["Sprint", "Hours"]), report)

    def test_gatekeeper_pass(self):
        """The gate passes on the committed golden file and threshold."""
        self.assertEqual(run_gatekeeper(repo_root=self.repo_root), 0)

    def test_golden_regression_detected(self):
        """A worse expected-domain rank than the golden file is a violation naming the intent."""
        golden = {"INTENT-001": {"top1_domain": "packages/auth", "rank": 1}}
        worse = {"INTENT-001": {"top1_domain": "root", "rank": 2}}
        same = {"INTENT-001": {"top1_domain": "packages/auth", "rank": 1}}
        lost = {"INTENT-001": {"top1_domain": "root", "rank": None}}
        better = {"INTENT-001": {"top1_domain": "packages/auth", "rank": 1}}
        self.assertEqual(find_regressions(golden, same), [])
        self.assertEqual(find_regressions({"INTENT-001": {"top1_domain": "root", "rank": 2}}, better), [])
        v = find_regressions(golden, worse)
        self.assertEqual(len(v), 1)
        self.assertEqual(v[0]["intent_id"], "INTENT-001")
        self.assertEqual(v[0]["expected_rank"], 1)
        self.assertEqual(v[0]["got_rank"], 2)
        self.assertEqual(find_regressions(golden, lost)[0]["got_rank"], None)

    def test_golden_negative_regression(self):
        golden = {"INTENT-030": {"top1_domain": "root", "rank": None, "no_match": True}}
        now = {"INTENT-030": {"top1_domain": "root", "rank": None, "no_match": False}}
        v = find_regressions(golden, now)
        self.assertEqual([x["intent_id"] for x in v], ["INTENT-030"])
        self.assertEqual(find_regressions(golden, golden), [])

    def test_gate_fails_on_claimed_better_rank(self):
        """A golden file that claims a better rank than reality makes the gate fail."""
        golden = build_golden(self.repo_root)
        target = next(k for k, v in golden.items() if v["rank"] is None or v["rank"] > 1)
        golden[target]["rank"] = 1
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "expected.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(golden, f)
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = run_gatekeeper(repo_root=self.repo_root, golden_path=path)
            self.assertEqual(code, 1)
            self.assertIn(target, buf.getvalue())

    def test_gate_output_deterministic(self):
        """Two gate runs print identical output (ignoring duration)."""
        outs = []
        for _ in range(2):
            buf = io.StringIO()
            with redirect_stdout(buf):
                run_gatekeeper(repo_root=self.repo_root)
            outs.append("\n".join(ln for ln in buf.getvalue().splitlines() if "duration" not in ln))
        self.assertEqual(outs[0], outs[1])
        self.assertEqual(build_golden(self.repo_root), build_golden(self.repo_root))

    # --- PR 31 review findings -------------------------------------------------

    def test_verify_runs_eval_gate(self):
        """CI runs only `make verify`, so the golden gate must be one of its prerequisites."""
        with open(os.path.join(self.repo_root, "Makefile"), encoding="utf-8") as f:
            verify = next(ln for ln in f if ln.startswith("verify:"))
        prereqs = verify.split(":", 1)[1].split("##", 1)[0].split()
        self.assertIn("eval-gate", prereqs)

    def test_positive_below_no_match_cutoff_reported(self):
        """Positive intents that score under NO_MATCH_SCORE are counted and shown, not hidden."""
        records = [
            _rec("packages/auth", ["packages/auth"], "packages/auth", ["packages/auth"], NO_MATCH_SCORE + 0.05),
            _rec("packages/database", ["packages/database"], "root", ["root"], NO_MATCH_SCORE - 0.01),
            _rec(None, [], "root", ["root"], NO_MATCH_SCORE - 0.01),
        ]
        s = calculate_eval_metrics(records)
        self.assertEqual(s.positive_below_no_match_pct, 50.0)
        self.assertEqual(s.to_dict()["positive_below_no_match_pct"], 50.0)

        class _R:
            summary = s
            records = []

        self.assertIn("Positive intents below the no-match cutoff", render_markdown_report(_R()))

    def test_gate_metric_label_says_top3(self):
        """The gate names its metric for what it counts (top-3 hits + correct no-matches)."""
        buf = io.StringIO()
        with redirect_stdout(buf):
            run_gatekeeper(repo_root=self.repo_root, threshold=1.0)
        out = json.loads(buf.getvalue())
        self.assertIn("top3_or_no_match_accuracy", out["metadata"])
        self.assertNotIn("accuracy", out["metadata"])
        msgs = [v["message"] for v in out["violations"] if v["rule"] == "Accuracy Threshold Gate"]
        self.assertEqual(len(msgs), 1)
        self.assertIn("Top-3 + no-match accuracy", msgs[0])

    def test_gate_rejects_non_object_golden(self):
        """A golden file that is valid JSON but not an object is a clean violation, not a crash."""
        for bad in ([], [{"INTENT-001": {"rank": 1}}], {"INTENT-001": 3}):
            with tempfile.TemporaryDirectory() as tmp:
                path = os.path.join(tmp, "expected.json")
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(bad, f)
                buf = io.StringIO()
                with redirect_stdout(buf):
                    code = run_gatekeeper(repo_root=self.repo_root, golden_path=path)
                self.assertEqual(code, 1)
                out = json.loads(buf.getvalue())
                self.assertTrue(
                    any("not a JSON object" in v["message"] for v in out["violations"]), out["violations"]
                )

    def test_accept_refuses_below_threshold_without_force(self):
        """eval-accept shows each rank change and will not freeze a run that fails the threshold."""
        current = build_golden(self.repo_root)
        target = sorted(current)[0]
        stale = json.loads(json.dumps(current))
        stale[target]["rank"] = 99
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "expected.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(stale, f)
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = accept(self.repo_root, golden_path=path, threshold=1.01)
            self.assertEqual(code, 1)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f), stale)
            self.assertIn(f"{target}: rank 99 -> {current[target]['rank']}", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = accept(self.repo_root, golden_path=path, threshold=1.01, force=True)
            self.assertEqual(code, 0)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f), current)

    def test_default_threshold_in_range(self):
        self.assertGreater(DEFAULT_THRESHOLD, 0.0)
        self.assertLessEqual(DEFAULT_THRESHOLD, 0.90)
        self.assertTrue(hasattr(RetrievalGatekeeperValidator, "execute_validation"))


if __name__ == "__main__":
    unittest.main()
