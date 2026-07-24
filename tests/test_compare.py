"""Tests that compare_csv correctly *detects* loss, not just that lossless
round trips pass. Run with: python3 -m unittest discover -s tests -t . -v
"""
import unittest
from pathlib import Path

from relproj.compare import compare_csv

FIXTURES = Path(__file__).parent / "fixtures"


class LossDetectionTests(unittest.TestCase):
    def test_corrupted_file_is_detected_as_lossy(self):
        original = FIXTURES / "10_lossy_case_original.csv"
        corrupted = FIXTURES / "10_lossy_case_corrupted.csv"
        report = compare_csv(original, corrupted)
        levels = {lv["level"]: lv for lv in report["levels"]}

        # Same row/column counts (reordering + leading-zero loss, not
        # row/column additions or removals) so shape alone still matches.
        self.assertEqual(levels["structural-level"]["status"], "pass")

        # Positional value comparison must catch the reordering and the
        # leading-zero loss ("007" -> "7", "042" -> "42").
        self.assertEqual(levels["value-level"]["status"], "fail")
        self.assertTrue(levels["value-level"]["details"]["issues"])

        # Row multiset comparison must also flag it: neither corrupted row
        # matches any original row exactly, because the employee_id values
        # were altered.
        self.assertEqual(levels["identity-level"]["status"], "fail")

        self.assertEqual(report["overall"], "fail")
        self.assertFalse(report["byte_identical"])

    def test_identical_file_is_byte_identical_and_not_flagged_as_failed(self):
        original = FIXTURES / "01_simple.csv"
        report = compare_csv(original, original)
        self.assertTrue(report["byte_identical"])
        levels = {lv["level"]: lv for lv in report["levels"]}
        self.assertEqual(levels["structural-level"]["status"], "pass")
        self.assertEqual(levels["value-level"]["status"], "pass")
        self.assertEqual(levels["identity-level"]["status"], "pass")
        # contextual-level and semantic-level are never auto-decided, even
        # for a byte-identical pair - the report must say so rather than
        # silently marking them as "pass".
        self.assertEqual(levels["contextual-level"]["status"], "not_automatically_checkable")
        self.assertEqual(levels["semantic-level"]["status"], "not_automatically_checkable")
        self.assertEqual(report["overall"], "pass_with_manual_review_required")

    def test_byte_identity_and_value_equality_are_reported_separately(self):
        # Same values, different on-disk quoting style: byte_identical must
        # be False even though value-level is a pass. This is the required
        # separation between byte-level and meaning-level equality.
        import csv
        import tempfile

        original = FIXTURES / "01_simple.csv"
        tmp_dir = Path(tempfile.mkdtemp())
        alt_path = tmp_dir / "requoted.csv"
        with open(original, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        with open(alt_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, quoting=csv.QUOTE_ALL)  # force quoting on every field
            writer.writerows(rows)

        report = compare_csv(original, alt_path)
        self.assertFalse(report["byte_identical"])
        levels = {lv["level"]: lv for lv in report["levels"]}
        self.assertEqual(levels["value-level"]["status"], "pass")


if __name__ == "__main__":
    unittest.main()
