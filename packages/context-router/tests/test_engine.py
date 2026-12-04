import os
import unittest
import tempfile
import shutil
from context_router.engine import ContextSearchEngine, MAX_CONTEXT_CHARS, PLANNED_NOTE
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
        synth = self.engine.search("auth middleware", top_k=1, include_root_governance=True)["synthesized_context"]
        self.assertTrue(synth.startswith("### Universal Root Governance (AGENTS.md)"))
        self.assertNotIn("**Core Monorepo Invariants:**", synth)

    def test_root_governance_opt_in(self):
        self.engine.build_index()
        default = self.engine.search("auth middleware", top_k=1)
        self.assertNotIn("root_governance", default)
        self.assertNotIn("Root Governance", default["synthesized_context"])
        self.assertNotIn("Unidirectional Dependency", default["synthesized_context"])

        opted = self.engine.search("auth middleware", top_k=1, include_root_governance=True)
        self.assertEqual(opted["root_governance"]["source"], "AGENTS.md")
        self.assertTrue(opted["synthesized_context"].startswith("### Universal Root Governance (AGENTS.md)"))
        self.assertIn("Unidirectional Dependency", opted["synthesized_context"])

    def test_planned_domain_note(self):
        path = os.path.join(self.repo_root, "packages/database/AGENTS.md")
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write("---\nstatus: planned\n---\n" + text)
        self.engine.build_index()

        res = self.engine.search("PostgreSQL connection pool and transactions", top_k=1)
        self.assertEqual(res["primary_domain"], "packages/database")
        self.assertTrue(res["results"][0]["planned"])
        block = res["synthesized_context"].split("1. **[packages/database]", 1)[1]
        self.assertTrue(block.split("\n", 1)[1].lstrip().startswith(PLANNED_NOTE))

        auth = self.engine.search("Implement auth middleware", top_k=1)
        self.assertFalse(auth["results"][0]["planned"])
        self.assertNotIn(PLANNED_NOTE, auth["synthesized_context"])

    def test_context_cap(self):
        path = os.path.join(self.repo_root, "packages/auth/AGENTS.md")
        with open(path, "a", encoding="utf-8") as f:
            for i in range(40):
                f.write(f"\n## {i}. Auth middleware rule {i}\n\n" + ("Auth middleware token rule. " * 40) + "\n")
        self.engine.build_index()
        # Long excerpts come from summaries; force long ones by asking for many sections.
        res = self.engine.search("auth middleware token rule", top_k=40)
        synth = res["synthesized_context"]
        self.assertLessEqual(len(synth), MAX_CONTEXT_CHARS)
        self.assertTrue(synth.endswith("[truncated — narrow with domain=packages/auth]"))

        short = self.engine.search("auth middleware", top_k=1)["synthesized_context"]
        self.assertNotIn("[truncated", short)


if __name__ == "__main__":
    unittest.main()
