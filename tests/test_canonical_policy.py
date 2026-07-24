"""Tests for the docs/19 Grand Rule: Canonical Relations store only
objectively observable facts; subjective/social classifications (friend,
colleague, family, ...) must never be promoted to relation_kind, must
never be auto-symmetrized, and must be flagged if left undeclared.

Run with: python3 -m unittest discover -s tests -t . -v
"""
import csv
import unittest
from pathlib import Path

from relproj.analysis import co_occurrence_analysis
from relproj.canonical_policy import (
    NON_CANONICAL_LABEL_TERMS,
    assert_no_canonical_relation_kind_is_subjective,
    find_non_canonical_terms,
    warn_uncategorized_subjective_terms,
)
from relproj.ingest_network import csv_to_row_relations
from relproj.project_network import edge_list_projection, mermaid_flowchart

FIXTURES = Path(__file__).parent / "fixtures"


def _ingest_contact(*, source_label_columns=None):
    return csv_to_row_relations(
        FIXTURES / "contact_network.csv",
        relation_kind="contact",
        role_columns={"subject": "subject", "contact": "contact"},
        directed=True,
        source_label_columns=source_label_columns,
    )


def _ingest_referral():
    return csv_to_row_relations(
        FIXTURES / "referral_chain.csv",
        relation_kind="referral",
        role_columns={"referrer": "referrer", "referred": "referred"},
        directed=True,
    )


class FindTermsTests(unittest.TestCase):
    def test_finds_known_terms_case_insensitively(self):
        self.assertEqual(find_non_canonical_terms("Friend"), ["friend"])
        self.assertEqual(find_non_canonical_terms("close colleague"), ["close", "colleague"])
        self.assertEqual(find_non_canonical_terms("2026-01-01"), [])

    def test_term_list_matches_grand_rule_examples(self):
        expected = {
            "friend",
            "family",
            "colleague",
            "trusted",
            "close",
            "important",
            "vip",
            "influencer",
            "mentor",
            "enemy",
        }
        self.assertEqual(NON_CANONICAL_LABEL_TERMS, frozenset(expected))


class UndeclaredSourceLabelWarningTests(unittest.TestCase):
    def test_warns_when_relationship_and_sphere_are_left_as_plain_attributes(self):
        doc = _ingest_contact(source_label_columns=None)
        warnings = warn_uncategorized_subjective_terms(doc)
        self.assertTrue(any("relationship" in w and "colleague" in w for w in warnings))
        self.assertTrue(any("relationship" in w and "friend" in w for w in warnings))
        self.assertTrue(any("sphere" in w and "family" in w for w in warnings))

    def test_no_warnings_once_declared_as_source_label(self):
        doc = _ingest_contact(source_label_columns={"relationship", "sphere"})
        warnings = warn_uncategorized_subjective_terms(doc)
        self.assertEqual(warnings, [])

    def test_referral_chain_needs_no_source_label_declaration(self):
        """None of referral_chain.csv's attribute values match the banned
        term list, so no warnings should ever appear for it."""
        doc = _ingest_referral()
        self.assertEqual(warn_uncategorized_subjective_terms(doc), [])


class RelationKindNeverSubjectiveTests(unittest.TestCase):
    def test_no_fixture_stores_a_subjective_relation_kind(self):
        for doc in (_ingest_contact(source_label_columns={"relationship", "sphere"}), _ingest_referral()):
            self.assertEqual(assert_no_canonical_relation_kind_is_subjective(doc), [])
            for rel in doc.relations:
                self.assertNotIn(rel.relation_kind.lower(), NON_CANONICAL_LABEL_TERMS)

    def test_detects_a_deliberately_bad_relation_kind(self):
        """Sanity check that the checker actually catches something -
        construct a RowRelation whose relation_kind is itself subjective
        and confirm it is flagged."""
        from relproj.model import RowRelation, RowRelationDocument, ColumnDef

        bad_doc = RowRelationDocument(
            format="relation-projection.poc.network.v1",
            source_document="synthetic.csv",
            source_sheet="Sheet1",
            columns=[ColumnDef(index=0, name="a"), ColumnDef(index=1, name="b")],
            relations=[RowRelation(relation_id="rel-friend-000001", relation_kind="friend", directed=True, row_index=1, fields=[])],
        )
        warnings = assert_no_canonical_relation_kind_is_subjective(bad_doc)
        self.assertEqual(len(warnings), 1)
        self.assertIn("friend", warnings[0])


class MermaidNeverLeaksSourceLabelsTests(unittest.TestCase):
    def test_full_contact_network_mermaid_never_shows_banned_terms(self):
        doc = _ingest_contact(source_label_columns={"relationship", "sphere"})
        text, _ = mermaid_flowchart(doc)
        lowered = text.lower()
        for term in NON_CANONICAL_LABEL_TERMS:
            self.assertNotIn(term, lowered, f"Mermaid output unexpectedly contains {term!r}")

    def test_edge_list_separates_attributes_from_source_labels(self):
        doc = _ingest_contact(source_label_columns={"relationship", "sphere"})
        report = edge_list_projection(doc)
        for edge in report["edges"]:
            self.assertNotIn("relationship", edge["attributes"])
            self.assertNotIn("sphere", edge["attributes"])
        # at least one edge really does carry the source_label data, just
        # in the separate, clearly-labeled bucket
        self.assertTrue(any(e["source_labels"].get("relationship") == "friend" for e in report["edges"]))


class NoAutomaticSymmetryTests(unittest.TestCase):
    def test_relation_count_equals_csv_row_count_exactly(self):
        """No relation (symmetric or otherwise) is synthesized beyond
        what is literally present in the source CSV - one row in, one
        RowRelation out, every time."""
        with open(FIXTURES / "contact_network.csv", newline="", encoding="utf-8") as f:
            row_count = sum(1 for _ in csv.reader(f)) - 1  # minus header
        doc = _ingest_contact(source_label_columns={"relationship", "sphere"})
        self.assertEqual(len(doc.relations), row_count)

    def test_a_to_b_friend_label_does_not_create_b_to_a(self):
        doc = _ingest_contact(source_label_columns={"relationship", "sphere"})
        friend_pairs = [
            (
                next(f.value.raw for f in rel.role_fields() if f.name == "subject"),
                next(f.value.raw for f in rel.role_fields() if f.name == "contact"),
            )
            for rel in doc.relations
            if any(f.name == "relationship" and f.value.raw == "friend" for f in rel.source_label_fields())
        ]
        self.assertTrue(friend_pairs)
        for subj, contact in friend_pairs:
            reversed_exists = any(
                next(f.value.raw for f in rel.role_fields() if f.name == "subject") == contact
                and next(f.value.raw for f in rel.role_fields() if f.name == "contact") == subj
                for rel in doc.relations
            )
            self.assertFalse(
                reversed_exists,
                f"found an auto-generated reverse relation for ({subj}, {contact}) that isn't in the source CSV",
            )


class CoOccurrenceAnalysisTests(unittest.TestCase):
    def test_analysis_is_tagged_and_does_not_mutate_input(self):
        referral_doc = _ingest_referral()
        contact_doc = _ingest_contact(source_label_columns={"relationship", "sphere"})
        before = (len(referral_doc.relations), len(contact_doc.relations))

        result = co_occurrence_analysis([referral_doc, contact_doc], a="山田太郎", b="鈴木花子")

        self.assertEqual(result["kind"], "analysis")
        self.assertEqual(result["signal_count"], 6)
        self.assertEqual(sorted(result["relation_kinds_observed"]), ["contact", "referral"])
        self.assertEqual((len(referral_doc.relations), len(contact_doc.relations)), before)

    def test_analysis_never_reads_source_label_values(self):
        """Even though several of the underlying rows are labeled
        "friend"/"colleague", the analysis *data* (evidence, roles,
        relation_kinds_observed - everything except the static
        human-readable policy explanation in "note") must not contain
        those words anywhere - it only reports role membership and
        relation_kind, never source_label content."""
        contact_doc = _ingest_contact(source_label_columns={"relationship", "sphere"})
        result = co_occurrence_analysis([contact_doc], a="山田太郎", b="鈴木花子")
        import json

        data_only = {k: v for k, v in result.items() if k != "note"}
        text = json.dumps(data_only, ensure_ascii=False).lower()
        for term in NON_CANONICAL_LABEL_TERMS:
            self.assertNotIn(term, text)

    def test_unrelated_pair_has_zero_signals(self):
        contact_doc = _ingest_contact(source_label_columns={"relationship", "sphere"})
        result = co_occurrence_analysis([contact_doc], a="山田太郎", b="伊藤三郎")
        self.assertEqual(result["signal_count"], 0)
        self.assertEqual(result["evidence"], [])


if __name__ == "__main__":
    unittest.main()
