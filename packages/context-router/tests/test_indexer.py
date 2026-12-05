import json
import os
import unittest
from context_router.indexer import (
    RepositoryContextScanner,
    parse_agents_file,
    extract_keywords_from_markdown,
    extract_summary,
)
from fixture_repo import create_fixture_repo


class TestIndexer(unittest.TestCase):
    def setUp(self):
        # A fixture repository: the example domains of a template copy are gone after onboarding.
        self.fixture = create_fixture_repo()
        self.addCleanup(self.fixture.cleanup)
        self.repo_root = self.fixture.name

    def test_extract_keywords(self):
        text = "This module implements `verifyToken(token)` and uses **Argon2id** password hashing."
        keywords = extract_keywords_from_markdown(text)
        self.assertIn("verifyToken", keywords)
        self.assertIn("Argon2id", keywords)

    def test_extract_summary(self):
        text = "# Title\n\nThis is the first sentence. This is the second sentence."
        summary = extract_summary(text)
        self.assertTrue(summary.startswith("This is the first sentence"))

    def test_parse_agents_file(self):
        auth_agents = os.path.join(self.repo_root, "packages", "auth", "AGENTS.md")
        parsed = parse_agents_file(auth_agents, self.repo_root)
        self.assertEqual(parsed["domain"], "packages/auth")
        self.assertEqual(parsed["parent"], "packages")
        self.assertGreater(len(parsed["chunks"]), 1)
        self.assertTrue(any("Public Contract" in s for s in parsed["section_titles"]))

    def test_scanner_topological_map(self):
        scanner = RepositoryContextScanner(self.repo_root)
        scanned = scanner.scan()
        domains = [item["domain"] for item in scanned]
        self.assertIn("root", domains)
        self.assertIn("packages/auth", domains)

        topo_map = scanner.build_topological_map(scanned)
        self.assertIn("root", topo_map["domains"])
        self.assertIn("packages/auth", topo_map["domains"])
        self.assertIn("packages", topo_map["hierarchy"])

        md_map = scanner.render_markdown_map(topo_map)
        self.assertIn("Monorepo Context Topology Map", md_map)
        self.assertIn("packages/auth", md_map)

    def test_planned_status_in_index_and_map(self):
        fixture = create_fixture_repo()
        try:
            path = os.path.join(fixture.name, "packages", "database", "AGENTS.md")
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
            with open(path, "w", encoding="utf-8") as f:
                f.write('---\nstatus: "planned"\n---\n' + text)

            scanner = RepositoryContextScanner(fixture.name)
            topo_map = scanner.build_topological_map(scanner.scan())
            self.assertEqual(topo_map["domains"]["packages/database"]["status"], "planned")
            self.assertEqual(topo_map["domains"]["packages/auth"]["status"], "active")

            md_map = scanner.render_markdown_map(topo_map)
            db_row = next(line for line in md_map.splitlines() if line.startswith("| **`packages/database`**"))
            self.assertIn("(planned — no code yet)", db_row)
            self.assertEqual(db_row.split(" | ")[4].strip(), "—")
            auth_row = next(line for line in md_map.splitlines() if line.startswith("| **`packages/auth`**"))
            self.assertNotIn("planned", auth_row)
        finally:
            fixture.cleanup()

    def _write(self, root: str, rel_path: str, text: str) -> None:
        path = os.path.join(root, rel_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_scanner_skips_nested_checkout(self):
        fixture = create_fixture_repo()
        try:
            self._write(fixture.name, "nested/wt/.git", "gitdir: /elsewhere\n")
            self._write(fixture.name, "nested/wt/AGENTS.md", "# Nested root\n")
            self._write(fixture.name, "nested/wt/packages/auth/AGENTS.md", "# Nested auth\n")

            domains = [item["domain"] for item in RepositoryContextScanner(fixture.name).scan()]
            self.assertIn("packages/auth", domains)
            self.assertEqual([d for d in domains if d.startswith("nested/wt")], [])
        finally:
            fixture.cleanup()

    def test_scanner_skips_claude_worktrees(self):
        fixture = create_fixture_repo()
        try:
            self._write(fixture.name, ".claude/worktrees/wt/AGENTS.md", "# Worktree root\n")

            domains = [item["domain"] for item in RepositoryContextScanner(fixture.name).scan()]
            self.assertIn("packages/auth", domains)
            self.assertEqual([d for d in domains if d.startswith(".claude/worktrees")], [])
        finally:
            fixture.cleanup()

    def _artifact_state(self, root: str):
        state = {}
        for name in ("INDEX.json", "MAP.md"):
            path = os.path.join(root, name)
            with open(path, "rb") as f:
                state[name] = (f.read(), os.stat(path).st_mtime_ns)
        return state

    def _age_artifacts(self, root: str) -> None:
        """Backdate both files and their generated_at, so a rewrite always shows."""
        index_path = os.path.join(root, "INDEX.json")
        with open(index_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        data["generated_at"] = "2000-01-01T00:00:00Z"
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        for name in ("INDEX.json", "MAP.md"):
            os.utime(os.path.join(root, name), ns=(1_000_000_000, 1_000_000_000))

    def test_write_artifacts_keeps_files_when_only_timestamp_changes(self):
        fixture = create_fixture_repo()
        try:
            scanner = RepositoryContextScanner(fixture.name)
            scanner.write_artifacts(scanner.scan())
            self._age_artifacts(fixture.name)
            before = self._artifact_state(fixture.name)

            written = scanner.write_artifacts(scanner.scan())

            self.assertEqual(self._artifact_state(fixture.name), before)
            self.assertEqual(written, {})
        finally:
            fixture.cleanup()

    def test_write_artifacts_rebuilds_corrupt_index(self):
        fixture = create_fixture_repo()
        try:
            scanner = RepositoryContextScanner(fixture.name)
            scanner.write_artifacts(scanner.scan())
            index_path = os.path.join(fixture.name, "INDEX.json")
            with open(index_path, "w", encoding="utf-8") as f:
                f.write("<<<<<<< HEAD\nnot json\n")

            written = scanner.write_artifacts(scanner.scan())

            with open(index_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.assertIn("packages/auth", data["domains"])
            self.assertEqual(sorted(written), ["index_json"])
        finally:
            fixture.cleanup()

    def test_index_unchanged_ignores_only_generated_at(self):
        old = {"version": "1", "generated_at": "2000-01-01T00:00:00Z", "domains": {}}
        same = {"version": "1", "generated_at": "2026-12-05T00:00:00Z", "domains": {}}
        self.assertTrue(RepositoryContextScanner.index_unchanged(old, same))
        self.assertFalse(RepositoryContextScanner.index_unchanged(old, {"version": "1", "domains": {}, "extra": None}))
        self.assertFalse(RepositoryContextScanner.index_unchanged({"version": "1"}, {"version": "1", "domains": None}))
        self.assertFalse(RepositoryContextScanner.index_unchanged(None, same))

    def test_write_artifacts_rewrites_on_content_change(self):
        fixture = create_fixture_repo()
        try:
            scanner = RepositoryContextScanner(fixture.name)
            scanner.write_artifacts(scanner.scan())
            self._age_artifacts(fixture.name)
            before = self._artifact_state(fixture.name)

            self._write(fixture.name, "packages/billing/AGENTS.md", "# Billing Package\n\nBilling rules.\n")
            written = scanner.write_artifacts(scanner.scan())

            self.assertEqual(sorted(written), ["index_json", "map_md"])

            after = self._artifact_state(fixture.name)
            for name in ("INDEX.json", "MAP.md"):
                self.assertNotEqual(after[name], before[name], name)
            with open(os.path.join(fixture.name, "INDEX.json"), "r", encoding="utf-8") as f:
                data = json.load(f)
            self.assertIn("packages/billing", data["domains"])
            self.assertNotEqual(data["generated_at"], "2000-01-01T00:00:00Z")
        finally:
            fixture.cleanup()


if __name__ == "__main__":
    unittest.main()
