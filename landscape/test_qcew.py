from pathlib import Path
import json
import unittest
from qcew_view import render_qcew, validate_qcew


class QcewTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).parent / "issues/2026-12-22-qcew.json").read_text())["qcew"]

    def test_baseline(self):
        html = render_qcew(self.data)
        for expected in ("+728", "+0.22%", "330,700", "+900", "analyst projection", "December 16", "not been independently"):
            self.assertIn(expected, html)

    def test_missing_or_invalid_annual_record(self):
        self.data["annual"].pop()
        with self.assertRaises(ValueError):
            validate_qcew(self.data)

    def test_missing_projection_is_allowed(self):
        self.data.pop("projection")
        self.assertNotIn("analyst projection", render_qcew(self.data))

if __name__ == "__main__":
    unittest.main()
