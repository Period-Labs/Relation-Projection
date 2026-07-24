"""Confirms the existing attribute-table pipeline (relproj.ingest /
relproj.project) is not implicitly a "person roster" tool: it round-trips
non-person CSVs (inventory, event schedule, equipment log, key-value
config) with no changes, and semantics.py's column-name mapping does not
leak into any special handling of these unrelated domains - every column
in these fixtures should resolve to relation_type="unresolved" (docs/17,
docs/99 decision 13).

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


class NonPersonRoundTripTests(unittest.TestCase):
    FIXTURE_NAMES = [
        "11_inventory.csv",
        "12_event_schedule.csv",
        "13_equipment_inspection.csv",
        "14_key_value_config.csv",
    ]

    def test_structural_and_value_level_pass(self):
        for name in self.FIXTURE_NAMES:
            with self.subTest(fixture=name):
                original = FIXTURES / name
                regenerated = _roundtrip(original)
                report = compare_csv(original, regenerated)
                levels = {lv["level"]: lv for lv in report["levels"]}
                self.assertEqual(levels["structural-level"]["status"], "pass", levels["structural-level"])
                self.assertEqual(levels["value-level"]["status"], "pass", levels["value-level"])
                self.assertEqual(levels["identity-level"]["status"], "pass", levels["identity-level"])
                self.assertEqual(_read_rows(original), _read_rows(regenerated))

    def test_no_column_is_treated_as_a_known_relation_type(self):
        """None of these domains' column names appear in the person-centric
        KNOWN_COLUMN_SEMANTICS table, so every cell must come back
        unresolved. If this ever fails, semantics.py has started making
        assumptions that reach beyond the roster PoC."""
        for name in self.FIXTURE_NAMES:
            with self.subTest(fixture=name):
                doc = csv_to_relations(FIXTURES / name)
                for record in doc.records:
                    for cell in record.cells:
                        self.assertEqual(
                            cell.relation_type,
                            "unresolved",
                            f"{name}: column {cell.source.column_name!r} unexpectedly "
                            f"resolved to {cell.relation_type!r}",
                        )
                        self.assertEqual(cell.interpretation_status, InterpretationStatus.UNRESOLVED)


class InventoryTests(unittest.TestCase):
    def test_leading_zero_product_codes_preserved(self):
        original = FIXTURES / "11_inventory.csv"
        regenerated = _roundtrip(original)
        rows = _read_rows(regenerated)
        self.assertEqual(rows[1][0], "00123")
        self.assertEqual(rows[2][0], "00456")

    def test_same_product_name_different_code_not_merged(self):
        doc = csv_to_relations(FIXTURES / "11_inventory.csv")
        self.assertEqual(len(doc.records), 3)
        names = [
            c.value.raw for r in doc.records for c in r.cells if c.source.column_name == "商品名"
        ]
        codes = [
            c.value.raw for r in doc.records for c in r.cells if c.source.column_name == "商品コード"
        ]
        self.assertEqual(names.count("ノートA"), 2)
        self.assertEqual(len(set(codes)), 3)  # all three codes remain distinct


class EventScheduleTests(unittest.TestCase):
    def test_empty_end_time_is_empty_not_missing(self):
        doc = csv_to_relations(FIXTURES / "12_event_schedule.csv")
        last = doc.records[-1]
        end_time = next(c for c in last.cells if c.source.column_name == "終了時刻")
        self.assertEqual(end_time.value.presence, Presence.EMPTY)
        self.assertEqual(end_time.value.raw, "")

    def test_same_content_different_datetime_both_kept(self):
        doc = csv_to_relations(FIXTURES / "12_event_schedule.csv")
        contents = [
            c.value.raw for r in doc.records for c in r.cells if c.source.column_name == "内容"
        ]
        self.assertEqual(contents.count("定例会議"), 2)


class EquipmentInspectionTests(unittest.TestCase):
    def test_multiple_inspection_rows_for_same_equipment_kept_separate(self):
        doc = csv_to_relations(FIXTURES / "13_equipment_inspection.csv")
        eq_ids = [
            c.value.raw for r in doc.records for c in r.cells if c.source.column_name == "設備番号"
        ]
        self.assertEqual(eq_ids.count("EQ-001"), 2)
        self.assertEqual(len(doc.records), 3)

    def test_embedded_newline_in_notes_survives_round_trip(self):
        original = FIXTURES / "13_equipment_inspection.csv"
        regenerated = _roundtrip(original)
        self.assertEqual(_read_rows(original), _read_rows(regenerated))
        rows = _read_rows(regenerated)
        self.assertIn("\n", rows[2][3])


class KeyValueConfigTests(unittest.TestCase):
    def test_duplicate_keys_not_merged(self):
        doc = csv_to_relations(FIXTURES / "14_key_value_config.csv")
        keys = [c.value.raw for r in doc.records for c in r.cells if c.source.column_name == "key"]
        self.assertEqual(keys.count("timeout"), 2)
        self.assertEqual(len(doc.records), 4)

    def test_unknown_column_preserved(self):
        doc = csv_to_relations(FIXTURES / "14_key_value_config.csv")
        updated_by_cells = [
            c for r in doc.records for c in r.cells if c.source.column_name == "updated_by"
        ]
        self.assertEqual(len(updated_by_cells), 4)
        for c in updated_by_cells:
            self.assertEqual(c.relation_type, "unresolved")

    def test_missing_vs_empty_distinguished(self):
        doc = csv_to_relations(FIXTURES / "14_key_value_config.csv")
        # row 3 (retries): value="" and updated_by="" -> both EMPTY (present, blank)
        retries = doc.records[2]
        value_cell = next(c for c in retries.cells if c.source.column_name == "value")
        updated_by_cell = next(c for c in retries.cells if c.source.column_name == "updated_by")
        self.assertEqual(value_cell.value.presence, Presence.EMPTY)
        self.assertEqual(updated_by_cell.value.presence, Presence.EMPTY)

        # row 4 (debug_mode): ragged row, updated_by column absent -> MISSING
        debug_mode = doc.records[3]
        missing_cell = next(c for c in debug_mode.cells if c.source.column_name == "updated_by")
        self.assertEqual(missing_cell.value.presence, Presence.MISSING)
        self.assertIsNone(missing_cell.value.raw)


class RecordIdIsNotAPersonIdTests(unittest.TestCase):
    """record_id must be a transformation-scoped bookkeeping id regardless
    of domain - it should never be confused with, or derived from, any
    notion of a person/entity identity (docs/05, docs/99 decision 17)."""

    def test_record_id_is_positional_not_content_derived(self):
        for name in NonPersonRoundTripTests.FIXTURE_NAMES:
            doc = csv_to_relations(FIXTURES / name)
            for i, record in enumerate(doc.records, start=1):
                self.assertEqual(record.record_id, f"rec-{i:06d}")
                # record_id never equals any cell's raw value
                for cell in record.cells:
                    self.assertNotEqual(record.record_id, cell.value.raw)


if __name__ == "__main__":
    unittest.main()
