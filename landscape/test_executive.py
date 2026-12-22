import unittest
import json
from pathlib import Path
from datetime import date
from executive_view import summarize
from build import report_type, eligibility_label, read_issues
from executive_intelligence import differences
from executive_view import render_executive


class ExecutiveTests(unittest.TestCase):
    def test_december_baseline(self):
        d = json.loads(Path(__file__).with_name("issues").joinpath("2026-12-22-executive.json").read_text())["executive"]
        self.assertEqual(len(d["sources"]), 10)
        self.assertEqual(len({r["kind"] for r in d["sources"]}), 7)
        self.assertEqual(d["qcew"]["monthly"][-1]["jobs"], 331399)
        self.assertEqual(d["qcew"]["monthly"][-1]["month"], "2026-06")
        self.assertEqual(len(d["events"]["items"]), 5)
        self.assertTrue(all(i["source"].startswith("https://member.rbtc.tech/") for i in d["events"]["items"]))
        self.assertEqual(d["policy"]["issue_date"], "2026-12-18")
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

    def test_latest_snapshot_carries_forward(self):
        d = summarize("2027-01", date(2027, 1, 6), [r for r in read_issues() if r[0] <= date(2026,12,22)], report_type)["executive"]
        self.assertIsNone(d["formations"])
        self.assertIsNone(d["employment"])
        self.assertEqual(d["qcew"]["monthly"][-1]["month"], "2026-06")
        self.assertEqual(d["policy"]["issue_date"], "2026-12-18")
        self.assertEqual(d["changes"]["previous"], "2026-12-22-executive")
        self.assertTrue(any("Reporting month changed" in n for n in d["changes"]["notes"]))

    def test_changes_use_stable_funding_ids_and_coverage(self):
        old = {"month": "2026-12", "startup": [], "formations": {"count":120,"days":7},
               "funding": {"current":[{"id":"a","title":"Open A","timing":"Jan 5"}], "watch":[]}}
        new = {"month": "2026-12", "startup": [], "formations": {"count":231,"days":14},
               "funding": {"current":[{"id":"a","title":"Renamed A","timing":"Jan 8"}], "watch":[]}}
        notes = " ".join(differences(new, ("previous", old))["notes"])
        self.assertIn("120 over 7 covered days", notes)
        self.assertIn("Renamed A", notes)
        self.assertNotIn("Funding tracker additions", notes)

    def test_feed_and_dashboard_scope(self):
        issue = json.loads(Path(__file__).with_name("issues").joinpath("2026-12-22-executive.json").read_text())
        self.assertIn("Ecosystem Partners", eligibility_label(issue))
        self.assertNotIn("Gold", eligibility_label(issue))
        html = render_executive(issue["executive"])
        for heading in ("Executive Summary", "Changes Since Last Briefing", "Regional Economic Dashboard", "Legislative &amp; Policy Intelligence", "Strategic Outlook &amp; Executive Actions"):
            self.assertIn(heading, html)
        self.assertNotIn("slack.com", html)
        feed = json.loads(Path(__file__).parents[1].joinpath("public/landscape-reports/feed.json").read_text())
        entry = next(i for i in feed["items"] if i["id"].endswith("2026-12-22-executive/"))
        self.assertNotIn("executive", entry["_landscape"])
        self.assertNotIn("airport", json.dumps(entry).lower())

    def test_no_sources(self):
        with self.assertRaises(ValueError):
            summarize("2027-01", date(2027, 1, 31), [], report_type)

if __name__ == "__main__":
    unittest.main()
