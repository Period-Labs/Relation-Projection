"""Tests for the docs/19 Grand Rule: Canonical Relations store only
objectively observable facts. The gate is POSITIVE (a required
canonical_basis for relation_kind, and explicit attribute_columns opt-in
for fields) - NON_CANONICAL_LABEL_TERMS is an advisory lint only, never
the mechanism that decides canonicity (docs/99 decision 23).

Run with: python3 -m unittest discover -s tests -t . -v
"""
import csv
import unittest
from pathlib import Path

from relproj.analysis import co_occurrence_analysis
from relproj.canonical_policy import (
    NON_CANONICAL_LABEL_TERMS,
    find_non_canonical_terms,
    lint_attribute_fields_for_known_terms,
    lint_relation_kind_for_known_terms,
)
from relproj.ingest_network import csv_to_row_relations
from relproj.project_network import edge_list_projection, mermaid_flowchart

FIXTURES = Path(__file__).parent / "fixtures"

CONTACT_BASIS = (
    "each row is a contact link recorded by an internal system (roster, sales log, "
    "business card exchange, etc.) - any observer reading the same source reaches "
    "the same record"
)
CONTACT_CANONICAL_ATTRIBUTES = {"strength", "last_contact_at", "context", "source"}

REFERRAL_BASIS = (
    "each row is a recorded introduction event (who introduced whom, when, in what "
    "context) - any observer reading the same row reaches the same record"
)
REFERRAL_CANONICAL_ATTRIBUTES = {"introduced_at", "context", "referral_type", "status"}


def _ingest_contact(*, attribute_columns=None):
    """Default: relationship/sphere are NOT promoted, so they fall to the
    default source_label bucket. Pass attribute_columns explicitly to
    simulate a caller who (perhaps mistakenly) promotes them instead."""
    if attribute_columns is None:
        attribute_columns = set(CONTACT_CANONICAL_ATTRIBUTES)
    return csv_to_row_relations(
        FIXTURES / "contact_network.csv",
        relation_kind="contact",
        canonical_basis=CONTACT_BASIS,
        role_columns={"subject": "subject", "contact": "contact"},
        attribute_columns=attribute_columns,
        directed=True,
    )


def _ingest_referral():
    return csv_to_row_relations(
        FIXTURES / "referral_chain.csv",
        relation_kind="referral",
        canonical_basis=REFERRAL_BASIS,
        role_columns={"referrer": "referrer", "referred": "referred"},
        attribute_columns=set(REFERRAL_CANONICAL_ATTRIBUTES),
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


class PositiveRuleGateTests(unittest.TestCase):
    """The actual gate is canonical_basis + explicit attribute_columns -
    not the blacklist. These tests exercise that gate directly."""

    def test_missing_canonical_basis_is_rejected(self):
        with self.assertRaises(ValueError):
            csv_to_row_relations(
                FIXTURES / "contact_network.csv",
                relation_kind="contact",
                canonical_basis="",
                role_columns={"subject": "subject", "contact": "contact"},
            )

    def test_column_cannot_be_both_attribute_and_source_label(self):
        with self.assertRaises(ValueError):
            csv_to_row_relations(
                FIXTURES / "contact_network.csv",
                relation_kind="contact",
                canonical_basis=CONTACT_BASIS,
                role_columns={"subject": "subject", "contact": "contact"},
                attribute_columns={"source"},
                source_label_columns={"source"},
            )

    def test_unlisted_column_defaults_to_source_label_regardless_of_its_value(self):
        """A column containing a value that matches NO blacklist term at
        all must still default to source_label unless explicitly
        promoted - proving canonicity is never granted merely by
        escaping a word filter."""
        import tempfile

        tmp_dir = Path(tempfile.mkdtemp())
        csv_path = tmp_dir / "novel.csv"
        csv_path.write_text("subject,contact,tier\nA,B,priority-high\n", encoding="utf-8")

        doc = csv_to_row_relations(
            csv_path,
            relation_kind="contact",
            canonical_basis="test fixture for the positive-rule default",
            role_columns={"subject": "subject", "contact": "contact"},
        )
        tier_field = next(f for f in doc.relations[0].fields if f.name == "tier")
        self.assertEqual(tier_field.kind, "source_label")
        self.assertEqual(tier_field.value.raw, "priority-high")
        # "priority-high" matches nothing in the blacklist at all
        self.assertEqual(find_non_canonical_terms("priority-high"), [])
        # and yet it was correctly kept out of Canonical attribute status
        self.assertEqual(doc.relations[0].attribute_fields(), [])

    def test_promoting_a_column_to_attribute_is_the_only_way_to_make_it_canonical(self):
        import tempfile

        tmp_dir = Path(tempfile.mkdtemp())
        csv_path = tmp_dir / "novel2.csv"
        csv_path.write_text("subject,contact,tier\nA,B,priority-high\n", encoding="utf-8")

        doc = csv_to_row_relations(
            csv_path,
            relation_kind="contact",
            canonical_basis="test fixture for explicit promotion",
            role_columns={"subject": "subject", "contact": "contact"},
            attribute_columns={"tier"},
        )
        tier_field = next(f for f in doc.relations[0].fields if f.name == "tier")
        self.assertEqual(tier_field.kind, "attribute")


class AdvisoryLintTests(unittest.TestCase):
    """NON_CANONICAL_LABEL_TERMS is a lint, not a gate: it can flag a
    careless promotion, but its silence never proves correctness and its
    warnings never block or rewrite anything."""

    def test_lint_flags_relationship_and_sphere_if_carelessly_promoted(self):
        doc = _ingest_contact(attribute_columns=CONTACT_CANONICAL_ATTRIBUTES | {"relationship", "sphere"})
        warnings = lint_attribute_fields_for_known_terms(doc)
        self.assertTrue(any("relationship" in w and "colleague" in w for w in warnings))
        self.assertTrue(any("relationship" in w and "friend" in w for w in warnings))
        self.assertTrue(any("sphere" in w and "family" in w for w in warnings))

    def test_no_lint_warnings_when_left_at_the_default_source_label(self):
        doc = _ingest_contact()  # relationship/sphere NOT promoted
        self.assertEqual(lint_attribute_fields_for_known_terms(doc), [])

    def test_referral_chain_attributes_trigger_no_lint_warnings(self):
        doc = _ingest_referral()
        self.assertEqual(lint_attribute_fields_for_known_terms(doc), [])

    def test_lint_does_not_prove_correctness(self):
        """A clean lint result is not proof of objectivity - "tier":
        "priority-high" promoted to attribute triggers no lint warning
        (no blacklist term matches) even though nobody has verified it is
        genuinely Canonical. This is expected and documented, not a bug:
        the lint is advisory, not a validator."""
        import tempfile

        tmp_dir = Path(tempfile.mkdtemp())
        csv_path = tmp_dir / "novel3.csv"
        csv_path.write_text("subject,contact,tier\nA,B,priority-high\n", encoding="utf-8")
        doc = csv_to_row_relations(
            csv_path,
            relation_kind="contact",
            canonical_basis="deliberately unexamined promotion, for the test",
            role_columns={"subject": "subject", "contact": "contact"},
            attribute_columns={"tier"},
        )
        self.assertEqual(lint_attribute_fields_for_known_terms(doc), [])


class RelationKindNeverSubjectiveTests(unittest.TestCase):
    def test_no_fixture_stores_a_subjective_relation_kind(self):
        for doc in (_ingest_contact(), _ingest_referral()):
            self.assertEqual(lint_relation_kind_for_known_terms(doc), [])
            for rel in doc.relations:
                self.assertNotIn(rel.relation_kind.lower(), NON_CANONICAL_LABEL_TERMS)

    def test_detects_a_deliberately_bad_relation_kind_as_a_lint_hint(self):
        """Sanity check that the lint actually catches something obvious
        - it is still only a hint (kind stays whatever was declared), not
        a rejection."""
        from relproj.model import RowRelation, RowRelationDocument, ColumnDef

        bad_doc = RowRelationDocument(
            format="relation-projection.poc.network.v1",
            source_document="synthetic.csv",
            source_sheet="Sheet1",
            canonical_basis="claimed to be canonical",
            columns=[ColumnDef(index=0, name="a"), ColumnDef(index=1, name="b")],
            relations=[
                RowRelation(
                    relation_id="rel-friend-000001",
                    relation_kind="friend",
                    directed=True,
                    row_index=1,
                    fields=[],
                )
            ],
        )
        hints = lint_relation_kind_for_known_terms(bad_doc)
        self.assertEqual(len(hints), 1)
        self.assertIn("friend", hints[0])
        # the lint is advisory only - it does not alter the stored data
        self.assertEqual(bad_doc.relations[0].relation_kind, "friend")


class MermaidNeverLeaksSourceLabelsTests(unittest.TestCase):
    def test_full_contact_network_mermaid_never_shows_banned_terms(self):
        doc = _ingest_contact()
        text, _ = mermaid_flowchart(doc)
        lowered = text.lower()
        for term in NON_CANONICAL_LABEL_TERMS:
            self.assertNotIn(term, lowered, f"Mermaid output unexpectedly contains {term!r}")

    def test_edge_list_separates_attributes_from_source_labels(self):
        doc = _ingest_contact()
        report = edge_list_projection(doc)
        for edge in report["edges"]:
            self.assertNotIn("relationship", edge["attributes"])
            self.assertNotIn("sphere", edge["attributes"])
        self.assertTrue(any(e["source_labels"].get("relationship") == "friend" for e in report["edges"]))


class NoAutomaticSymmetryTests(unittest.TestCase):
    def test_relation_count_equals_csv_row_count_exactly(self):
        with open(FIXTURES / "contact_network.csv", newline="", encoding="utf-8") as f:
            row_count = sum(1 for _ in csv.reader(f)) - 1  # minus header
        doc = _ingest_contact()
        self.assertEqual(len(doc.relations), row_count)

    def test_a_to_b_friend_label_does_not_create_b_to_a(self):
        doc = _ingest_contact()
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
        contact_doc = _ingest_contact()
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
        contact_doc = _ingest_contact()
        result = co_occurrence_analysis([contact_doc], a="山田太郎", b="鈴木花子")
        import json

        data_only = {k: v for k, v in result.items() if k != "note"}
        text = json.dumps(data_only, ensure_ascii=False).lower()
        for term in NON_CANONICAL_LABEL_TERMS:
            self.assertNotIn(term, text)

    def test_unrelated_pair_has_zero_signals(self):
        contact_doc = _ingest_contact()
        result = co_occurrence_analysis([contact_doc], a="山田太郎", b="伊藤三郎")
        self.assertEqual(result["signal_count"], 0)
        self.assertEqual(result["evidence"], [])


if __name__ == "__main__":
    unittest.main()
