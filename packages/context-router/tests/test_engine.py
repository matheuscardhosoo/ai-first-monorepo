import os
import unittest
import tempfile
import shutil
from context_router.engine import ContextSearchEngine
from fixture_repo import create_fixture_repo


class TestContextSearchEngine(unittest.TestCase):
    def setUp(self):
        self.fixture = create_fixture_repo()
        self.repo_root = self.fixture.name
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_context.db")
        self.engine = ContextSearchEngine(repo_root=self.repo_root, db_path=self.db_path)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        self.fixture.cleanup()

    def test_build_index_and_search(self):
        # Index the repository
        res = self.engine.build_index()
        self.assertEqual(res["status"], "success")
        self.assertGreater(res["domains_indexed"], 0)
        self.assertGreater(res["chunks_indexed"], 0)

        # Test searching for "Implement auth middleware"
        search_res = self.engine.search("Implement auth middleware", top_k=3)
        self.assertEqual(search_res["primary_domain"], "packages/auth")
        self.assertGreater(len(search_res["results"]), 0)

        top_match = search_res["results"][0]
        self.assertEqual(top_match["domain"], "packages/auth")
        self.assertGreater(top_match["score"], 0.3)
        self.assertIn("packages/auth/AGENTS.md", top_match["file_path"])

    def test_best_score_present(self):
        self.engine.build_index()
        res = self.engine.search("Implement auth middleware", top_k=3)
        self.assertEqual(res["best_score"], res["results"][0]["score"])
        empty = self.engine.search("Implement auth middleware", top_k=3, domain_filter="no/such/domain")
        self.assertEqual(empty["best_score"], 0.0)

    def test_database_search(self):
        self.engine.build_index()
        search_res = self.engine.search("PostgreSQL connection pool and transactions", top_k=3)
        self.assertEqual(search_res["primary_domain"], "packages/database")
        self.assertIn("packages/database/AGENTS.md", search_res["results"][0]["file_path"])

    def test_domain_filtering(self):
        self.engine.build_index()
        search_res = self.engine.search("tokens", top_k=5, domain_filter="packages/auth")
        for match in search_res["results"]:
            self.assertEqual(match["domain"], "packages/auth")

    def _write_root(self, text):
        with open(os.path.join(self.repo_root, "AGENTS.md"), "w", encoding="utf-8") as f:
            f.write(text)

    def test_root_governance_reads_hard_rules(self):
        self._write_root(
            "# Root Title\n\n"
            "First paragraph of the root file.\n\n"
            "## Commands\n\n"
            "1. Not a rule.\n\n"
            "## Hard rules\n"
            "1. `apps/` may import `packages/`.\n"
            "2. Write in English.\n"
            "10. Bound output: `cmd 2>&1 | tail -n 50`.\n\n"
            "## Where to look\n"
            "- Elsewhere.\n"
        )
        gov = self.engine._get_root_governance()
        self.assertEqual(
            gov["invariants"],
            [
                "`apps/` may import `packages/`.",
                "Write in English.",
                "Bound output: `cmd 2>&1 | tail -n 50`.",
            ],
        )
        self.assertEqual(gov["title"], "Root Title")
        self.assertEqual(gov["summary"], "First paragraph of the root file.")

    def test_root_governance_without_hard_rules(self):
        self._write_root("# Root Title\n\nSummary.\n\n## Other\n1. **Old style:** rule.\n")
        gov = self.engine._get_root_governance()
        self.assertEqual(gov["invariants"], [])
        synth = self.engine.search("auth middleware", top_k=1)["synthesized_context"]
        self.assertTrue(synth.startswith("### Universal Root Governance (Always-On SOT: AGENTS.md)"))
        self.assertNotIn("**Core Monorepo Invariants:**", synth)


if __name__ == "__main__":
    unittest.main()
