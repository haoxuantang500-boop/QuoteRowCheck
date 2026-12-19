import importlib.util
import unittest
from decimal import Decimal
from check import check_row, load_rows, SAMPLE


class QuoteTests(unittest.TestCase):
    def test_sample(self):
        results = [check_row(row) for row in load_rows(SAMPLE)]
        self.assertEqual([r[2] for r in results], ["Amount mismatch", "", "", ""])
        self.assertEqual(results[0][:2], (Decimal("90.00"), Decimal("10.00")))
        self.assertEqual(sum(r[0] for r in results), Decimal("260.00"))

    def test_correct_amount(self):
        self.assertEqual(check_row(["Cables", "12", "7.50", "90.00"])[2], "")

    def test_exact_cents(self):
        self.assertEqual(check_row(["Clips", "3", "0.10", "0.30"])[1], 0)

    def test_missing_quantity(self):
        self.assertEqual(check_row(["Cables", "", "7.50", "0"])[2], "Check quantity")

    def test_unsupported_formats_need_review(self):
        for price in ["7,50", "USD 4.00", "NaN", "", "4.567", None]:
            with self.subTest(price=price):
                self.assertIsNone(check_row(["Test", "1", price, "0"])[0])

    def test_missing_column(self):
        self.assertEqual(check_row(["Cable", "12", "7.50"])[2], "Expected four columns")

    @unittest.skipUnless(importlib.util.find_spec("pdfplumber"), "Optional PDF reader")
    def test_pdf_matches_csv(self):
        self.assertEqual(load_rows(SAMPLE.with_suffix(".pdf")), load_rows(SAMPLE))


if __name__ == "__main__":
    unittest.main()
