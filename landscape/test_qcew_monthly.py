import csv
import io
import json
from pathlib import Path
import unittest
from qcew_monthly import FIPS, read_quarter, apply_monthly
from qcew_view import render_qcew

def fixture(missing=None, duplicate=False, suppressed=None):
    fields = ["area_fips","own_code","industry_code","size_code","year","qtr","disclosure_code","oty_disclosure_code"]
    fields += [f"month{n}_emplvl" for n in range(1,4)]
    fields += [f"oty_month{n}_emplvl_chg" for n in range(1,4)]
    buffer = io.StringIO()
    w = csv.DictWriter(buffer, fieldnames=fields)
    w.writeheader()
    for k in FIPS:
        if k == missing: continue
        row = dict(zip(fields, [k,"0","10","0","2026","1","N" if k==suppressed else "","",1000,1010,1020,10,20,30]))
        w.writerow(row)
        if duplicate: w.writerow(row)
    buffer.seek(0)
    return buffer

class MonthlyTest(unittest.TestCase):
    def test_aggregate_and_render(self):
        rows = read_quarter(fixture(), 2026, 1)
        self.assertEqual(rows[-1]["jobs"], 18360)
        self.assertEqual(rows[-1]["prior_jobs"], 17820)
        issue=json.loads((Path(__file__).parent/"issues/2026-12-22-qcew.json").read_text())
        issue["qcew"].pop("projection")
        updated=apply_monthly(issue,rows,[{"name":"BLS","url":"https://www.bls.gov/"}],"2026-12-22")
        html=render_qcew(updated["qcew"])
        for token in ("March 2026", "18,360", "+540", "+180", "Roanoke County", "Roanoke City"):
            self.assertIn(token, html)
    def test_reject_incomplete_duplicate_suppressed(self):
        for opts in ({"missing":"51005"},{"duplicate":True},{"suppressed":"51005"}):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                read_quarter(fixture(**opts),2026,1)
    def test_reject_mismatched_projection(self):
        issue=json.loads((Path(__file__).parent/"issues/2026-12-22-qcew.json").read_text())
        with self.assertRaises(ValueError):
            apply_monthly(issue,read_quarter(fixture(),2026,1),[],"2026-12-22")

if __name__=="__main__":
    unittest.main()
