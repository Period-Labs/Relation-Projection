"""Tests for the RowRelation model (docs/18): CSVs where a row is itself
an n-ary Relation between named roles, rather than a record with
attributes. Covers the referral_chain and contact_network fixtures, plus
a domain-agnostic sanity check that proves ingest_network has no
hardcoded knowledge of "referral", "contact", or people at all.

Run with: python3 -m unittest discover -s tests -t . -v
"""
import csv
import tempfile
import unittest
from pathlib import Path

from relproj.ingest_network import csv_to_row_relations
from relproj.model import Presence
from relproj.project_network import (
    context_grouped_projection,
    edge_list_projection,
    hub_centered_projection,
    mermaid_flowchart,
    row_relations_to_csv,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _read_rows(path: Path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def _roundtrip_network(doc, name: str) -> Path:
    out_dir = Path(tempfile.mkdtemp())
    out_path = out_dir / f"regenerated_{name}"
    row_relations_to_csv(doc, out_path)
    return out_path


class DomainAgnosticIngestTests(unittest.TestCase):
    """csv_to_row_relations must work for completely made-up role names
    and relation kinds unrelated to referral/contact - proving there is
    no hidden assumption about people or about those two specific
    domains."""

    def test_ingest_network_works_for_arbitrary_role_and_kind_names(self):
        tmp_dir = Path(tempfile.mkdtemp())
        csv_path = tmp_dir / "widgets.csv"
        csv_path.write_text("from_part,to_part,note\nBOLT-1,NUT-2,fits\n", encoding="utf-8")

        doc = csv_to_row_relations(
            csv_path,
            relation_kind="assembled_with",
            canonical_basis="each row is a physical assembly record scanned at production time",
            role_columns={"from_part": "upstream", "to_part": "downstream"},
            attribute_columns={"note"},
            directed=True,
        )
        self.assertEqual(len(doc.relations), 1)
        rel = doc.relations[0]
        self.assertEqual(rel.relation_kind, "assembled_with")
        role_names = sorted(f.name for f in rel.role_fields())
        self.assertEqual(role_names, ["downstream", "upstream"])
        attr_names = [f.name for f in rel.attribute_fields()]
        self.assertEqual(attr_names, ["note"])

        edges = edge_list_projection(doc)["edges"]
        self.assertEqual(len(edges), 1)
        self.assertEqual(edges[0]["from"]["value"], "BOLT-1")
        self.assertEqual(edges[0]["to"]["value"], "NUT-2")


class ReferralChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = FIXTURES / "referral_chain.csv"
        cls.doc = csv_to_row_relations(
            cls.path,
            relation_kind="referral",
            canonical_basis=(
                "each row is a recorded introduction event (who introduced whom, when, "
                "in what context) - any observer reading the same row reaches the same record"
            ),
            role_columns={"referrer": "referrer", "referred": "referred"},
            attribute_columns={"introduced_at", "context", "referral_type", "status"},
            directed=True,
        )

    def test_row_count_and_roles(self):
        self.assertEqual(len(self.doc.relations), 10)
        for rel in self.doc.relations:
            self.assertEqual(sorted(f.name for f in rel.role_fields()), ["referred", "referrer"])
            # relation_id must never be usable as a person identifier
            for f in rel.fields:
                self.assertNotEqual(rel.relation_id, f.value.raw)

    def test_csv_round_trip_is_exact(self):
        regenerated = _roundtrip_network(self.doc, "referral_chain.csv")
        self.assertEqual(_read_rows(self.path), _read_rows(regenerated))

    def test_branching_one_referrer_multiple_referred(self):
        edges = edge_list_projection(self.doc)["edges"]
        from_yamada = [e for e in edges if e["from"]["value"] == "山田太郎"]
        referred = {e["to"]["value"] for e in from_yamada}
        self.assertTrue({"鈴木花子", "高橋一郎"}.issubset(referred))

    def test_merging_multiple_referrers_same_referred(self):
        edges = edge_list_projection(self.doc)["edges"]
        to_sato = [e for e in edges if e["to"]["value"] == "佐藤次郎"]
        referrers = {e["from"]["value"] for e in to_sato}
        self.assertEqual(referrers, {"鈴木花子", "高橋一郎"})

    def test_cycle_is_preserved(self):
        edges = edge_list_projection(self.doc)["edges"]
        pairs = {(e["from"]["value"], e["to"]["value"]) for e in edges}
        self.assertIn(("山田太郎", "鈴木花子"), pairs)
        self.assertIn(("鈴木花子", "佐藤次郎"), pairs)
        self.assertIn(("佐藤次郎", "山田太郎"), pairs)  # closes the loop

    def test_repeated_referral_between_same_pair_kept_as_two_relations(self):
        matches = [
            rel
            for rel in self.doc.relations
            if any(f.name == "referrer" and f.value.raw == "山田太郎" for f in rel.role_fields())
            and any(f.name == "referred" and f.value.raw == "鈴木花子" for f in rel.role_fields())
        ]
        self.assertEqual(len(matches), 2)
        self.assertNotEqual(matches[0].relation_id, matches[1].relation_id)
        contexts = {
            next(f.value.raw for f in rel.attribute_fields() if f.name == "context") for rel in matches
        }
        self.assertEqual(contexts, {"勉強会", "別件の紹介"})

    def test_empty_referrer_rows_are_origins_not_missing(self):
        origins = [
            rel
            for rel in self.doc.relations
            if next(f for f in rel.role_fields() if f.name == "referrer").value.presence == Presence.EMPTY
        ]
        self.assertEqual(len(origins), 2)
        referred_values = {
            next(f.value.raw for f in rel.role_fields() if f.name == "referred") for rel in origins
        }
        self.assertEqual(referred_values, {"山田太郎", "伊藤三郎"})

    def test_same_name_referred_from_different_contexts_not_disambiguated(self):
        """田中太郎 is referred twice, from two different people in two
        different contexts. This PoC cannot and does not decide whether
        it is the same 田中太郎 both times - both relations must survive
        untouched, and any graph view will show them sharing one node."""
        matches = [
            rel
            for rel in self.doc.relations
            if any(f.name == "referred" and f.value.raw == "田中太郎" for f in rel.role_fields())
        ]
        self.assertEqual(len(matches), 2)
        referrers = {
            next(f.value.raw for f in rel.role_fields() if f.name == "referrer") for rel in matches
        }
        self.assertEqual(referrers, {"鈴木花子", "高橋一郎"})

    def test_edge_list_reports_information_loss(self):
        report = edge_list_projection(self.doc)
        self.assertEqual(len(report["edges"]), 10)
        self.assertTrue(any("presence" in note or "同一性解決" in note for note in report["notes"]))

    def test_mermaid_full_chain(self):
        text, notes = mermaid_flowchart(self.doc)
        self.assertTrue(text.startswith("flowchart"))
        self.assertIn("山田太郎", text)
        self.assertIn("伊藤三郎", text)  # origin node still declared, even with no incoming edge
        self.assertTrue(notes)

    def test_mermaid_hub_centered_on_suzuki_only_includes_touching_edges(self):
        text, _ = mermaid_flowchart(self.doc, center="鈴木花子")
        self.assertIn("鈴木花子", text)
        # 高橋一郎's referral to 田中太郎 does not touch 鈴木花子, so 高橋一郎->田中太郎 edge is excluded
        # but 高橋一郎 as a node may still legitimately be absent entirely
        self.assertNotIn("株式会社", text)  # sanity: no unrelated node leaks in

    def test_hub_centered_projection_recenter(self):
        hub_a = hub_centered_projection(self.doc, center="山田太郎")
        hub_b = hub_centered_projection(self.doc, center="田中太郎")
        self.assertNotEqual(len(hub_a["relations"]), len(hub_b["relations"]))
        self.assertEqual(hub_b["center"], "田中太郎")
        self.assertEqual(len(hub_b["relations"]), 2)


class ContactNetworkTests(unittest.TestCase):
    """`relationship` and `sphere` are left out of attribute_columns, so
    they fall to the default source_label bucket: per the docs/19 Grand
    Rule, a column only becomes Canonical `attribute` by explicit,
    positive opt-in (never by default, never by escaping a blacklist), so
    values like "friend" or "colleague" must never be read via
    attribute_fields()."""

    @classmethod
    def setUpClass(cls):
        cls.path = FIXTURES / "contact_network.csv"
        cls.doc = csv_to_row_relations(
            cls.path,
            relation_kind="contact",
            canonical_basis=(
                "each row is a contact link recorded by an internal system (roster, sales log, "
                "business card exchange, etc.) - any observer reading the same source reaches "
                "the same record"
            ),
            role_columns={"subject": "subject", "contact": "contact"},
            attribute_columns={"strength", "last_contact_at", "context", "source"},
            directed=True,
            source_label_columns={"relationship", "sphere"},
        )

    def test_row_count(self):
        self.assertEqual(len(self.doc.relations), 8)

    def test_csv_round_trip_is_exact(self):
        regenerated = _roundtrip_network(self.doc, "contact_network.csv")
        self.assertEqual(_read_rows(self.path), _read_rows(regenerated))

    def test_same_pair_multiple_spheres(self):
        matches = [
            rel
            for rel in self.doc.relations
            if next(f.value.raw for f in rel.role_fields() if f.name == "subject") == "山田太郎"
            and next(f.value.raw for f in rel.role_fields() if f.name == "contact") == "鈴木花子"
        ]
        spheres = {
            next(f.value.raw for f in rel.source_label_fields() if f.name == "sphere") for rel in matches
        }
        self.assertEqual(spheres, {"work", "community"})
        # "sphere" must never leak into attribute_fields() once declared a source_label
        for rel in matches:
            self.assertNotIn("sphere", [f.name for f in rel.attribute_fields()])

    def test_same_pair_multiple_relationship_types(self):
        matches = [
            rel
            for rel in self.doc.relations
            if next(f.value.raw for f in rel.role_fields() if f.name == "subject") == "山田太郎"
            and next(f.value.raw for f in rel.role_fields() if f.name == "contact") == "鈴木花子"
        ]
        relationships = {
            next(f.value.raw for f in rel.source_label_fields() if f.name == "relationship")
            for rel in matches
        }
        self.assertIn("colleague", relationships)
        self.assertIn("client", relationships)
        self.assertIn("friend", relationships)

    def test_duplicate_source_for_same_fact_not_merged(self):
        friend_rows = [
            rel
            for rel in self.doc.relations
            if next(f.value.raw for f in rel.role_fields() if f.name == "subject") == "山田太郎"
            and next(f.value.raw for f in rel.role_fields() if f.name == "contact") == "鈴木花子"
            and next(f.value.raw for f in rel.source_label_fields() if f.name == "relationship") == "friend"
        ]
        self.assertEqual(len(friend_rows), 2)
        sources = {next(f.value.raw for f in rel.attribute_fields() if f.name == "source") for rel in friend_rows}
        self.assertEqual(sources, {"LinkedIn", "名刺交換"})

    def test_strength_and_last_contact_at_can_be_empty(self):
        empty_strength = [
            rel
            for rel in self.doc.relations
            if next(f for f in rel.attribute_fields() if f.name == "strength").value.presence
            == Presence.EMPTY
        ]
        self.assertTrue(empty_strength)
        empty_last_contact = [
            rel
            for rel in self.doc.relations
            if next(f for f in rel.attribute_fields() if f.name == "last_contact_at").value.presence
            == Presence.EMPTY
        ]
        self.assertTrue(empty_last_contact)

    def test_organization_can_be_a_contact_not_just_a_person(self):
        org_contacts = [
            rel
            for rel in self.doc.relations
            if next(f.value.raw for f in rel.role_fields() if f.name == "contact")
            in ("顧客A株式会社", "株式会社ABC商事")
        ]
        self.assertEqual(len(org_contacts), 2)

    def test_hub_centered_shows_shared_contact_from_multiple_subjects(self):
        hub = hub_centered_projection(self.doc, center="鈴木花子")
        subjects = {r["roles"]["subject"] for r in hub["relations"]}
        self.assertEqual(subjects, {"山田太郎", "高橋一郎"})
        self.assertEqual(len(hub["relations"]), 5)

    def test_context_grouped_by_sphere(self):
        """sphere is declared a source_label here, yet grouping by it still
        works - context_grouped_projection deliberately searches role-less
        fields regardless of kind, since viewing/grouping by a
        source-asserted label is a legitimate Projection (docs/19)."""
        grouped = context_grouped_projection(self.doc, group_by_field="sphere")
        self.assertEqual(
            {k: len(v) for k, v in grouped["groups"].items()},
            {"work": 3, "family": 1, "community": 3, "supplier": 1},
        )
        self.assertTrue(all(item["matched_field_kind"] == "source_label" for v in grouped["groups"].values() for item in v))

    def test_context_grouped_by_arbitrary_other_field(self):
        """Grouping must work for any field name, not just 'sphere' -
        proving 'sphere' has no special status in the code."""
        grouped = context_grouped_projection(self.doc, group_by_field="relationship")
        groups = {k: len(v) for k, v in grouped["groups"].items()}
        self.assertEqual(groups["friend"], 3)
        self.assertEqual(groups["client"], 2)

    def test_context_grouped_by_objective_attribute_reports_attribute_kind(self):
        """Grouping by a plain, objective attribute (not a source_label)
        must report matched_field_kind="attribute", so callers can tell
        the two cases apart."""
        grouped = context_grouped_projection(self.doc, group_by_field="source")
        for items in grouped["groups"].values():
            for item in items:
                self.assertEqual(item["matched_field_kind"], "attribute")

    def test_mermaid_reports_loss_notes(self):
        text, notes = mermaid_flowchart(self.doc)
        self.assertTrue(text.startswith("flowchart"))
        self.assertTrue(notes)
        self.assertTrue(any("属性" in n or "presence" in n for n in notes))


if __name__ == "__main__":
    unittest.main()
