import csv
from datetime import date
from pathlib import Path
import tempfile
import unittest
from sbir_collect import normalized_rows, regionalize, empty, refresh, minus_months
from sbir_view import quarter_data, digest, render_tracker, render_digest

DAY=date(2026,12,23)
FIELDS=["Company","Award Title","Agency","Branch","Phase","Program","Agency Tracking Number","Contract","Proposal Award Date","Award Year","Award Amount","City","State","Address1","Zip","RI Name","PI Name","UEI","Research Keywords","Company Website"]

def fake_geo(data):
    out=[]
    for row in csv.reader(data.decode().splitlines()):
        fips="121" if "BLACKSBURG" in row[2] else "059"
        out.append(f'{row[0]},address,Match,Exact,matched,coordinates,tiger,side,51,{fips}')
    return ("\n".join(out)+"\n").encode()

class SbirTest(unittest.TestCase):
    def get_rows(self):
        def rec(id, **kw):
            r=dict(zip(FIELDS,["Example Firm","Photonics <test>","NSF","","1","SBIR",id,id,"2026-11-20","2027","100000","Blacksburg","VA","1 Example","24060","","A Researcher","EXAMPLE1","optical","https://example.org"]))
            r.update(kw)
            return r
        records=[rec("A"),rec("A"),rec("B",**{"State":"CA","City":"San Diego","Program":"STTR","RI Name":"Virginia Tech","Company":"Partner Firm","UEI":"EXAMPLE2","Award Amount":"200000"}),
                 rec("C",**{"City":"Fairfax","Zip":"22030"}),rec("D",**{"Proposal Award Date":"2024-10-01"}),rec("E",**{"Proposal Award Date":"","Award Year":"2026"}),
                 rec("F",**{"State":"CA","RI Name":"Virginia Tech","Program":"SBIR"})]
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"test.csv"
            with path.open("w",newline="") as f:
                w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader(); w.writerows(records)
            return regionalize(normalized_rows(path,DAY),fake_geo)
    def test_regions_and_quarter(self):
        rows,c=self.get_rows()
        self.assertEqual(len(rows),3)
        self.assertEqual(c["va_candidates"],4)
        self.assertEqual(c["va_unresolved"],0)
        self.assertFalse(any("street" in r or "zip" in r for r in rows))
        state=refresh(empty(DAY),rows,c,DAY,("",""))
        self.assertTrue(state["baseline"])
        self.assertEqual(state["new_ids"],[])
        q=quarter_data(state)
        self.assertEqual(q["awards"],1)
        self.assertEqual(q["external"],1)
        self.assertEqual(q["dollars"],10000000)
        self.assertEqual(q["external_dollars"],20000000)
        html=render_tracker(state,"2026-12-21-sbir")
        self.assertIn("Photonics &lt;test&gt;",html)
        self.assertIn("FY 2026 · date unavailable",html)
        self.assertIn("sbir-filter.js",html)
    def test_weekly_changes_and_failure(self):
        rows,c=self.get_rows()
        old=refresh(empty(DAY),rows,c,DAY,("",""))
        day=date(2026,12,28)
        new=[dict(r) for r in rows]
        new[0]["amount_cents"]=300000
        new.append(dict(new[0],id="new-award",tracking="new"))
        state=refresh(old,new,c,day,("",""))
        self.assertFalse(state["baseline"])
        self.assertEqual(state["new_ids"],["new-award"])
        self.assertEqual(len(state["changed_ids"]),1)
        d=digest(state,day)["sbir"]
        self.assertEqual(len(d["changes"]),2)
        self.assertIn("Newly discovered",render_digest(d))
        failed=dict(state,status="failed",new_ids=[],changed_ids=[])
        self.assertIn("failed",digest(failed,day)["lead"])
        self.assertIn("last verified snapshot",render_tracker(failed,""))
    def test_not_collected(self):
        state=empty(DAY)
        self.assertIsNone(quarter_data(state))
        self.assertIn("Awaiting source collection",render_tracker(state,""))
        self.assertIn("not zero",render_digest(digest(state,DAY)["sbir"]))
        self.assertEqual(minus_months(date(2024,2,29),24),date(2022,2,28))
