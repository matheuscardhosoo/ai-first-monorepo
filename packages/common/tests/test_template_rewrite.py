"""Tests for the identity rewrite in .ai/scripts/template_sync.py (stdlib unittest only).

Behavior @B-004-6. The needles and context rules are the identity rewrite table of the template
spec (section 2.3). The fixtures use made-up identities, so onboarding never rewrites this file.
"""

import importlib.util
import os
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPTS = os.path.join(REPO_ROOT, ".ai", "scripts")


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, filename))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


template_sync = _load("template_sync", "template_sync.py")

OLD = template_sync.Identity(
    name="tmpl-repo", repository="tmpl-owner/tmpl-repo", description="The old one-line description.",
    issue_prefix="XYZ",
)
NEW = template_sync.Identity(
    name="invoice-hub", repository="acme/invoice-hub", description="Invoices for small shops.", issue_prefix="INV",
)
PAIRS = [template_sync.RewritePair(old=OLD, new=NEW)]


def shared(text: str) -> str:
    return template_sync.rewrite_identity(text, PAIRS)


def starter(text: str) -> str:
    return template_sync.rewrite_identity(text, PAIRS, starter=True)


class RepositoryNeedleTest(unittest.TestCase):
    def test_rewrites_allowed_url_tails(self) -> None:
        for tail in (".git", "/issues", "/issues/12", "/pulls", "/actions", "/blob/master/AGENTS.md",
                     "/tree/master/docs", "", "/"):
            text = f"see https://github.com/tmpl-owner/tmpl-repo{tail} now"
            self.assertEqual(shared(text), f"see https://github.com/acme/invoice-hub{tail} now", tail)

    def test_rewrites_url_at_end_of_markdown_link_and_quote(self) -> None:
        self.assertEqual(shared("[x](https://github.com/tmpl-owner/tmpl-repo)"), "[x](https://github.com/acme/invoice-hub)")
        self.assertEqual(shared('"https://github.com/tmpl-owner/tmpl-repo"'), '"https://github.com/acme/invoice-hub"')

    def test_keeps_links_pinned_to_a_template_release(self) -> None:
        for kind in ("blob", "tree"):
            text = f"[ADR](https://github.com/tmpl-owner/tmpl-repo/{kind}/v0.1.0/docs/adr/0005-x.md)"
            self.assertEqual(starter(text), text)
            self.assertEqual(shared(text), text)

    def test_keeps_other_tails_and_longer_names(self) -> None:
        for text in ("https://github.com/tmpl-owner/tmpl-repo/compare/a...b",
                     "https://github.com/tmpl-owner/tmpl-repo-wt/issues",
                     "https://github.com/tmpl-owner/tmpl-repo/blob/feature/x.md"):
            self.assertEqual(shared(text), text)

    def test_bare_repository_is_kept_in_shared_files_and_rewritten_in_starter_files(self) -> None:
        text = "Unattended run for tmpl-owner/tmpl-repo."
        self.assertEqual(shared(text), text)
        self.assertEqual(starter(text), "Unattended run for acme/invoice-hub.")

    def test_rewrites_the_repository_value_of_the_site_config(self) -> None:
        self.assertEqual(shared("title: x\nrepository: tmpl-owner/tmpl-repo\n"), "title: x\nrepository: acme/invoice-hub\n")


class StarterNeedleTest(unittest.TestCase):
    def test_pages_url_and_baseurl_only_in_starter_files(self) -> None:
        text = 'url: https://tmpl-owner.github.io/tmpl-repo/guide/\nbaseurl: "/tmpl-repo"\n'
        self.assertEqual(starter(text), 'url: https://acme.github.io/invoice-hub/guide/\nbaseurl: "/invoice-hub"\n')
        self.assertEqual(shared(text), text)

    def test_name_and_description_only_in_starter_files(self) -> None:
        text = "# tmpl-repo\n\nThe old one-line description.\n"
        self.assertEqual(starter(text), "# invoice-hub\n\nInvoices for small shops.\n")
        self.assertEqual(shared(text), text)

    def test_name_is_a_whole_token(self) -> None:
        text = "../tmpl-repo-wt/PLAN-1 and tmpl-repos"
        self.assertEqual(starter(text), text)

    def test_name_inside_a_pinned_link_is_kept(self) -> None:
        text = "https://github.com/tmpl-owner/tmpl-repo/blob/v1.2.3/README.md"
        self.assertEqual(starter(text), text)


class PrefixNeedleTest(unittest.TestCase):
    def test_rewrites_placeholder_and_numbers(self) -> None:
        text = "XYZ-NN: title; PLAN-XYZ-NN-01; see XYZ-12."
        self.assertEqual(shared(text), "INV-NN: title; PLAN-INV-NN-01; see INV-12.")

    def test_keeps_other_forms(self) -> None:
        for text in ("XYZ: x", "XYZ-abc", "AXYZ-12", "9XYZ-NN", "xyz-12", "XYZ-"):
            self.assertEqual(shared(text), text, text)


class PairsTest(unittest.TestCase):
    def test_no_pair_changes_nothing(self) -> None:
        self.assertEqual(template_sync.rewrite_identity("XYZ-NN tmpl-owner/tmpl-repo", [], starter=True),
                         "XYZ-NN tmpl-owner/tmpl-repo")

    def test_a_new_value_that_holds_the_old_value_is_not_rewritten_twice(self) -> None:
        new = template_sync.Identity(name="tmpl-repo-2", repository="tmpl-owner/tmpl-repo-2",
                                     description="d", issue_prefix="XYZ")
        pairs = [template_sync.RewritePair(old=OLD, new=new)]
        self.assertEqual(template_sync.rewrite_identity("# tmpl-repo", pairs, starter=True), "# tmpl-repo-2")

    def test_pairs_apply_in_order(self) -> None:
        middle = template_sync.Identity(name="mid", repository="mid-owner/mid", description="m", issue_prefix="MID")
        pairs = [template_sync.RewritePair(old=OLD, new=NEW), template_sync.RewritePair(old=middle, new=NEW)]
        text = "https://github.com/tmpl-owner/tmpl-repo/issues https://github.com/mid-owner/mid/issues MID-NN"
        self.assertEqual(template_sync.rewrite_identity(text, pairs),
                         "https://github.com/acme/invoice-hub/issues https://github.com/acme/invoice-hub/issues INV-NN")


class IdentityOfAnswersTest(unittest.TestCase):
    def test_answers_become_the_product_identity(self) -> None:
        answers = template_sync.Answers(name="invoice-hub", owner="acme", description="Invoices for small shops.",
                                        prefix="INV")
        self.assertEqual(template_sync.identity_of(answers), NEW)


if __name__ == "__main__":
    unittest.main()
