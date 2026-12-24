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
        self.assertIn("<h1>SBIR | STTR Tracker</h1>",html)
        self.assertIn('class="sbir-lapse"',html)
        self.assertIn("October 1, 2025, through April 12, 2026",html)
        self.assertNotIn('sbir-section" open',html)
        regional=html.split('<h2>Regional activity</h2>',1)[1].split('</section>',1)[0]
        self.assertIn("How does VA Region 2 stack up nationally?",regional)
        self.assertNotIn("geographically classified",regional)
        self.assertIn("geographically classified",html.split("<summary>Sources and methodology</summary>",1)[1])
        self.assertIn("—",regional)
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
        self.assertIn("No verified SBA records",render_tracker(state,""))
        self.assertIn("not zero",render_digest(digest(state,DAY)["sbir"]))
        self.assertEqual(minus_months(date(2024,2,29),24),date(2022,2,28))

class CoverageV2Test(unittest.TestCase):
    def test_zip_proxy_excludes_boundary_crossers_and_labels_estimates(self):
        from sbir_collect import zcta_map
        raw=b"GEOID_ZCTA5_20|GEOID_COUNTY_20|AREALAND_PART\n24060|51121|100\n24060|51155|200\n24001|51121|100\n24001|51035|1\n22030|51059|100\n"
        crosswalk=zcta_map(raw)
        def candidate(aid,zip):
            return dict(id=aid,company="Firm",company_key="firm",title="Research",agency="NSF",branch="",program="SBIR",phase="Phase I",tracking=aid,contract=aid,date="2026-09-30",fiscal_year="2026",amount_cents=100,pi="",institution="",regional_institution="",city="Example",state="VA",website="",keywords="",street="",zip=zip)
        rows,c=regionalize([candidate("a","24060-1234"),candidate("b","24001"),candidate("c","22030"),candidate("d","99999")],zctas=crosswalk)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["region_method"],"zcta_proxy")
        self.assertEqual(rows[0]["county_fips"],"")
        self.assertEqual(c["va_zcta_region"],1)
        self.assertEqual(c["va_zcta_outside"],1)
        self.assertEqual(c["va_unresolved"],2)
        self.assertEqual(c["coverage_by_period"]["2026 Q3"]["unresolved"],2)

    def test_supplement_separate_and_deduplicated(self):
        from sbir_spending import collect, initial
        from sbir_collect import REGION2
        def request(payload):
            self.assertEqual(len(payload["filters"]["recipient_locations"]),18)
            return {"results":[{"generated_internal_id":"CONT_AWD_example","Award ID":"example","Start Date":"2026-09-30","Recipient Name":"Company","Description":"SBIR Phase I","Award Amount":12500,"Awarding Agency":"NASA"},
                               {"generated_internal_id":"CONT_AWD_unrelated","Award ID":"other","Start Date":"2026-09-30","Recipient Name":"Other","Description":"unrelated","Award Amount":12500}],"page_metadata":{"hasNext":False}}
        rows=collect(DAY,minus_months(DAY,24),REGION2,request)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["amount_cents"],1250000)
        state=empty(DAY); state["spending"]=initial(DAY,minus_months(DAY,24))
        self.assertIsNone(quarter_data(state))
        self.assertIn("80NSSC26C0196",render_tracker(state,""))
        self.assertNotIn('sbir-section" open',render_tracker(state,""))


class NationalComparisonTest(unittest.TestCase):
    def test_zero_vs_unavailable_and_national_counts(self):
        from sbir_view import quarterly_series,national_comparison
        c={"source_period_counts":{"2025 Q3":{"virginia":150,"national":2677},"2026 Q3":{"virginia":4,"national":112}}}
        html=national_comparison(quarterly_series([],DAY,c))
        self.assertIn('class="sbir-quarter-grid"',html)
        self.assertNotIn("<table",html)
        def card(label): return html.split(f'<h4>{label}</h4>',1)[1].split('</dl>',1)[0]
        self.assertIn('<dt>Region 2 awards</dt><dd>0</dd><',card("2026 Q4 (partial)"))
        self.assertIn('<dt>Virginia source records</dt><dd>0</dd>',card("2026 Q4 (partial)"))
        self.assertIn('<dt>Nationwide source records</dt><dd>0</dd>',card("2026 Q4 (partial)"))
        self.assertIn('<dt>Virginia source records</dt><dd>150</dd>',card("2025 Q3"))
        self.assertIn('<dt>Nationwide source records</dt><dd>2,677</dd>',card("2025 Q3"))
        self.assertIn('<dt>Nationwide source records</dt><dd>112</dd>',card("2026 Q3"))
        missing=national_comparison(quarterly_series([],DAY,{}))
        self.assertIn('<dt>Virginia source records</dt><dd>—</dd>',missing)
        self.assertIn('<dt>Nationwide source records</dt><dd>—</dd>',missing)


class SpendingLayoutTest(unittest.TestCase):
    def test_long_description_as_collapsed_details(self):
        from sbir_view import spending_table
        long="STTR PHASE I: MATERIALS RESEARCH -THE BROADER/COMMERCIAL IMPACT " + "Long source paragraph. "*160
        record=dict(id="ASST_NON_123",award_id="123",company="Example",date="2026-10-01",agency="NSF",description=long,amount_cents=30500000,source="USAspending keyword search")
        html=spending_table(dict(records=[record],status="collected",checked="2026-12-24",api_count=1))
        self.assertIn('class="table-scroll sbir-spending"',html)
        self.assertIn('<span class="sbir-spending-title">STTR PHASE I: MATERIALS RESEARCH</span>',html)
        self.assertIn('<details class="sbir-award-description"><summary>Full project description</summary>',html)
        self.assertIn("Long source paragraph.",html)
        self.assertIn("$305,000",html)
        self.assertNotIn('sbir-award-description" open',html)
        self.assertIn("ASST_NON_123",html)
    def test_short_description_and_missing_amount(self):
        from sbir_view import spending_table
        record=dict(id="CONT_AWD_example",award_id="123",company="Example",date="2026-10-01",agency="NASA",description="SBIR Phase II",amount_cents=None,source="Reviewed award page")
        html=spending_table(dict(records=[record],status="manual"))
        self.assertIn("SBIR Phase II",html)
        self.assertNotIn("Full project description",html)
        self.assertIn("Not reported",html)
        self.assertIn("Reviewed award page",html)
