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
        self.assertIn("Investors",eligibility_label(self.issue))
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
        self.assertEqual(POLICIES["capital"][3:],(32,64,True))
        self.assertEqual(health_status("capital",self.issue,sources_for("capital",self.issue)),"partial")
