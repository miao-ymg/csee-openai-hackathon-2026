import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "agent"))
from live_statement import verified_pdf_rows


class LiveStatementTests(unittest.TestCase):
    def test_extracts_layout_and_reconciles_evidence(self):
        sheet = verified_pdf_rows(
            "Policy ID  Insured name  Premium  Rate  Commission\n"
            "AB-2027-5021C  Example Person  $1,200.00  12.00%  $144.00\n"
            "TOTAL $144.00"
        )
        self.assertEqual(sheet["entries"], [["AB-2027-5021C", "Example Person", "1200.00", "12", "144.00"]])
        self.assertEqual(sheet["total"], "144.00")

    def test_missing_and_mismatched_totals_are_rejected(self):
        rows = "Policy ID  Insured name  Premium  Rate  Commission\nAB-2081  Test User  $1,200.00  12%  $144.00"
        for text in [rows, rows + "\nTOTAL $143.99"]:
            with self.assertRaises(ValueError):
                verified_pdf_rows(text)
