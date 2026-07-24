"""Round-trip tests: CSV -> Relation representation -> CSV.

Run with: python3 -m unittest discover -s tests -t . -v
"""
import csv
import tempfile
import unittest
from pathlib import Path

from relproj.compare import compare_csv
from relproj.ingest import csv_to_relations
from relproj.model import InterpretationStatus, Presence
from relproj.project import relations_to_csv

FIXTURES = Path(__file__).parent / "fixtures"


def _roundtrip(path: Path) -> Path:
    doc = csv_to_relations(path)
    out_dir = Path(tempfile.mkdtemp())
    out_path = out_dir / f"regenerated_{path.name}"
    relations_to_csv(doc, out_path)
    return out_path


def _read_rows(path: Path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


class LosslessRoundTripTests(unittest.TestCase):
    """Fixtures 1-9: structural-level and value-level must survive the
    round trip unchanged (this PoC never normalizes/drops/reorders data)."""

    FIXTURE_NAMES = [
        "01_simple.csv",
        "02_blank_cells.csv",
        "03_leading_zero.csv",
        "04_duplicate_rows.csv",
        "05_homonyms.csv",
        "06_unknown_column.csv",
        "07_quoting.csv",
        "08_column_order_matters.csv",
        "09_empty_string_vs_missing.csv",
    ]

    def test_structural_and_value_level_pass_for_all_fixtures(self):
        for name in self.FIXTURE_NAMES:
            with self.subTest(fixture=name):
                original = FIXTURES / name
                regenerated = _roundtrip(original)
                report = compare_csv(original, regenerated)
                levels = {lv["level"]: lv for lv in report["levels"]}
                self.assertEqual(levels["structural-level"]["status"], "pass", levels["structural-level"])
                self.assertEqual(levels["value-level"]["status"], "pass", levels["value-level"])
                self.assertEqual(levels["identity-level"]["status"], "pass", levels["identity-level"])
                self.assertNotEqual(report["overall"], "fail")

    def test_original_rows_recovered_exactly(self):
        for name in self.FIXTURE_NAMES:
            with self.subTest(fixture=name):
                original = FIXTURES / name
                regenerated = _roundtrip(original)
                self.assertEqual(_read_rows(original), _read_rows(regenerated))


class LeadingZeroTests(unittest.TestCase):
    def test_leading_zeros_preserved_as_strings(self):
        original = FIXTURES / "03_leading_zero.csv"
        doc = csv_to_relations(original)
        raws = [
            c.value.raw
            for r in doc.records
            for c in r.cells
            if c.source.column_name == "employee_id"
        ]
        self.assertIn("007", raws)
        self.assertIn("0042", raws)

        regenerated = _roundtrip(original)
        rows = _read_rows(regenerated)
        self.assertEqual(rows[1][3], "007")
        self.assertEqual(rows[2][3], "0042")


class DuplicateRowTests(unittest.TestCase):
    def test_duplicate_rows_not_collapsed(self):
        original = FIXTURES / "04_duplicate_rows.csv"
        doc = csv_to_relations(original)
        self.assertEqual(len(doc.records), 3)  # not deduplicated to 2
        record_ids = [r.record_id for r in doc.records]
        self.assertEqual(len(record_ids), len(set(record_ids)))  # each record still distinct

        regenerated = _roundtrip(original)
        rows = _read_rows(regenerated)
        data_rows = rows[1:]
        self.assertEqual(data_rows.count(["山田太郎", "taro@example.com", "営業部", "A-001"]), 2)


class HomonymTests(unittest.TestCase):
    def test_homonyms_are_not_merged(self):
        original = FIXTURES / "05_homonyms.csv"
        doc = csv_to_relations(original)
        # Two distinct records, no Resolution/merging performed by this PoC.
        self.assertEqual(len(doc.records), 2)
        self.assertNotEqual(doc.records[0].record_id, doc.records[1].record_id)

        names = [
            c.value.raw
            for r in doc.records
            for c in r.cells
            if c.relation_type == "named_as"
        ]
        self.assertEqual(names, ["田中太郎", "田中太郎"])

        emails = [
            c.value.raw
            for r in doc.records
            for c in r.cells
            if c.relation_type == "used_email"
        ]
        self.assertEqual(emails, ["tanaka.t1@example.com", "tanaka.t2@example.com"])

        regenerated = _roundtrip(original)
        rows = _read_rows(regenerated)
        self.assertEqual(len(rows), 3)  # header + 2 distinct rows, still separate


class UnknownColumnTests(unittest.TestCase):
    def test_unknown_column_is_unresolved_not_dropped(self):
        original = FIXTURES / "06_unknown_column.csv"
        doc = csv_to_relations(original)
        note_cells = [c for r in doc.records for c in r.cells if c.source.column_name == "備考"]
        self.assertEqual(len(note_cells), 2)
        for c in note_cells:
            self.assertEqual(c.relation_type, "unresolved")
            self.assertEqual(c.interpretation_status, InterpretationStatus.UNRESOLVED)
        self.assertEqual(note_cells[0].value.raw, "前任者から引継ぎ")

        regenerated = _roundtrip(original)
        rows = _read_rows(regenerated)
        self.assertEqual(rows[0][-1], "備考")
        self.assertEqual(rows[1][-1], "前任者から引継ぎ")


class QuotingTests(unittest.TestCase):
    def test_embedded_comma_newline_and_quote_survive(self):
        original = FIXTURES / "07_quoting.csv"
        regenerated = _roundtrip(original)
        orig_rows = _read_rows(original)
        regen_rows = _read_rows(regenerated)
        self.assertEqual(orig_rows, regen_rows)
        # sanity: the tricky values really are what we think they are
        self.assertEqual(orig_rows[1][0], "山田,太郎")
        self.assertEqual(orig_rows[1][4], "1行目\n2行目")
        self.assertEqual(orig_rows[2][4], '彼は"リーダー"です')


class ColumnOrderTests(unittest.TestCase):
    def test_column_order_preserved(self):
        original = FIXTURES / "08_column_order_matters.csv"
        doc = csv_to_relations(original)
        self.assertEqual([c.name for c in doc.columns], ["department", "name", "email", "employee_id"])
        regenerated = _roundtrip(original)
        rows = _read_rows(regenerated)
        self.assertEqual(rows[0], ["department", "name", "email", "employee_id"])


class MissingVsEmptyTests(unittest.TestCase):
    def test_missing_and_empty_are_distinguished(self):
        original = FIXTURES / "09_empty_string_vs_missing.csv"
        doc = csv_to_relations(original)

        # row 2 (鈴木花子) is a ragged row: employee_id column is MISSING
        suzuki = doc.records[1]
        employee_id_cell = next(c for c in suzuki.cells if c.source.column_name == "employee_id")
        self.assertEqual(employee_id_cell.value.presence, Presence.MISSING)
        self.assertIsNone(employee_id_cell.value.raw)

        # row 3 (佐藤次郎) has explicit empty strings, not missing
        sato = doc.records[2]
        for col in ("email", "department", "employee_id"):
            cell = next(c for c in sato.cells if c.source.column_name == col)
            self.assertEqual(cell.value.presence, Presence.EMPTY)
            self.assertEqual(cell.value.raw, "")

        regenerated = _roundtrip(original)
        rows = _read_rows(regenerated)
        self.assertEqual(len(rows[2]), 3)  # ragged row stays short (missing trailing field)
        self.assertEqual(len(rows[3]), 4)  # explicit empty strings stay as 4 fields


if __name__ == "__main__":
    unittest.main()
