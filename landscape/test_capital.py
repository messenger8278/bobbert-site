import copy
import unittest
from build import read_issues, report_type, eligibility_label
from capital_view import validate_capital, render_capital
from admin_view import sources_for,health_status,POLICIES

class CapitalTests(unittest.TestCase):
    def setUp(self):
        self.issue=next(i for _,slug,i in read_issues() if slug=="2026-12-23-capital")
        self.d=self.issue["capital"]
    def test_baseline(self):
        validate_capital(self.d)
        self.assertEqual(self.d["va"]["filings"],3727)
        self.assertEqual(self.d["region"]["notices"],54)
        self.assertEqual(self.d["region"]["tech"]["notices"],23)
        self.assertEqual(self.d["unmatched"],759)
        self.assertEqual(self.d["latest_quarter"],"2026Q3")
        self.assertEqual(self.d["va"]["tech"]["notices"],623)
        label=eligibility_label(self.issue)
        self.assertIn("Investors",label)
        self.assertIn("Ecosystem Partners",label)
        for tier in ("Gold", "Platinum", "Titanium", "Tech Companies", "Individual"):
            self.assertNotIn(tier,label)
    def test_inconsistent_totals_rejected(self):
        d=copy.deepcopy(self.d)
        d["region"]["notices"]+=1
        with self.assertRaises(ValueError): validate_capital(d)
    def test_public_aggregate_and_admin(self):
        html=render_capital(self.d)
        self.assertIn("79.6%",html)
        self.assertIn("759",html)
        self.assertIn("not complete regional totals",html)
        self.assertNotIn("accession",str(self.d))
        self.assertEqual(POLICIES["capital"][3:],(96,192,True))
        self.assertEqual(health_status("capital",self.issue,sources_for("capital",self.issue)),"partial")

    def test_readable_quarter_labels_and_collapsed_sources(self):
        html=render_capital(self.d)
        self.assertIn("2021 Q4–2026 Q3", html)
        self.assertNotRegex(html, r"\b\d{4}Q[1-4]\b")
        self.assertIn('<details class="capital-sources"><summary>Sources and methodology</summary>',html)
        self.assertIn("2026 Q3",self.issue["summary"])
        self.assertIn("2021 Q4–2026 Q3",sources_for("capital",self.issue)[0]["note"])

    def test_quarterly_edition_identity(self):
        html=render_capital(self.d)
        self.assertEqual(self.issue["title"],"Investor Digest")
        self.assertIn("2026 Q3 Edition",html)
        self.assertIn("<h3>Virginia Statewide Notices</h3>",html)
        self.assertIn("<h3>Region 2 Notices</h3>",html)
        self.assertIn("Weekly updates",html)
        self.assertIn("Not yet available",html)
        self.assertIn("Investor Members",self.issue["lead"])

    def test_ranked_transactions_and_heat_map(self):
        from capital_transactions_view import validate_transactions
        t=self.d["transactions"]
        validate_transactions(t)
        self.assertEqual(len(t["va"]),55)
        self.assertEqual(len(t["region"]),0)
        self.assertEqual(t["quarter"],"2026Q3")
        self.assertEqual(t["va"][0]["issuer"],"Twenty Technologies, Inc.")
        self.assertTrue(all("2026-07-01"<=r["filed"]<="2026-09-30" for r in t["va"]))
        html=render_capital(self.d)
        self.assertIn('<details class="capital-localities" open><summary>Investments by Locality</summary>',html)
        self.assertIn('<details class="capital-transactions" open><summary>Significant Capital Transactions</summary>',html)
        self.assertIn("Region 2 investment activity heat map",html)
        self.assertEqual(html.count('data-count-level='),18)
        self.assertIn('<option value="1yr" selected>1 year</option>',html)
        self.assertIn('Coverage: 2025 Q4–2026 Q3.',html)
        self.assertEqual(html.count('<tr data-fips='),18)
        self.assertIn('id="capital-locality-data"',html)
        self.assertIn("Virginia | Top 55",html)
        self.assertIn("2026 Q3 only",html)
        self.assertIn("No qualifying positive reported",html)
        self.assertNotIn("STREET1",str(t))


    def test_locality_windows(self):
        p=self.d["locality_periods"]
        for key,start,notices in (("5yr","2021Q4",54),("3yr","2023Q4",37),("1yr","2025Q4",14),("6m","2026Q2",5),("3m","2026Q3",2)):
            self.assertEqual(p[key]["start"],start)
            self.assertEqual(p[key]["end"],"2026Q3")
            self.assertEqual(len(p[key]["rows"]),18)
            self.assertEqual(sum(r["notices"] for r in p[key]["rows"]),notices)
        d=copy.deepcopy(self.d)
        d["locality_periods"]["1yr"]["rows"][0]["categories"]["other_issuer"]["sold"]+=1
        with self.assertRaises(ValueError): validate_capital(d)
        old=copy.deepcopy(self.d)
        old.pop("locality_periods")
        self.assertIn('Coverage: 2021 Q4–2026 Q3.',render_capital(old))
