import unittest
import json
from pathlib import Path
from datetime import date
from executive_view import summarize
from build import report_type


class ExecutiveTests(unittest.TestCase):
    def test_december_baseline(self):
        d = json.loads(Path(__file__).with_name("issues").joinpath("2026-12-22-executive.json").read_text())["executive"]
        self.assertEqual(len(d["sources"]), 7)
        self.assertEqual(d["formations"]["count"], 231)
        self.assertEqual(d["formations"]["days"], 14)
        self.assertEqual(d["formations"]["expected_days"], 22)
        self.assertEqual(d["formations"]["top_localities"][0], ["Roanoke City", 37])
        self.assertEqual(d["employment"]["count"], 307)
        self.assertEqual(d["employment"]["collected"], 5)
        self.assertEqual(len(d["startup"]), 11)
        self.assertEqual(len(d["funding"]["current"]), 6)
        self.assertEqual(len(d["funding"]["watch"]), 3)

    def test_overlap_and_reporting_date(self):
        def formation(day, start, end, records):
            return (date.fromisoformat(day), day, {"report_type": "formations", "title": "Formations",
                "formations": {"start": start, "end": end, "localities": {"x": "Local"},
                               "records": [{"date": d, "locality": "x"} for d in records]}})
        issues = [
            formation("2027-02-02", "2027-01-28", "2027-02-01", ["2027-01-28", "2027-01-31", "2027-02-01"]),
            formation("2027-01-30", "2027-01-25", "2027-01-29", ["2027-01-27", "2027-01-28", "2027-01-29"]),
        ]
        draft = summarize("2027-01", date(2027, 1, 31), issues, report_type)["executive"]
        self.assertEqual(draft["formations"]["count"], 3)
        final = summarize("2027-01", date(2027, 2, 2), issues, report_type)["executive"]
        self.assertEqual(final["formations"]["count"], 3)
        self.assertEqual(final["formations"]["days"], 7)
        self.assertFalse(final["partial_month"])
        self.assertIsNone(final["employment"])
        self.assertIsNone(final["funding"])

    def test_no_sources(self):
        with self.assertRaises(ValueError):
            summarize("2027-01", date(2027, 1, 31), [], report_type)

if __name__ == "__main__":
    unittest.main()
