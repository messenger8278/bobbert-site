import unittest
from build import read_issues, REPORT_ELIGIBILITY, eligibility_label
from ip_view import render_ip, validate_ip
from ip_prepare import make_issue
from admin_view import sources_for, health_status
class IPTests(unittest.TestCase):
    def test_demo(self):
        d=next(i for _,slug,i in read_issues() if slug=="2026-12-24-ip")
        self.assertEqual(d["source_health"],"partial")
        self.assertEqual(d["title"],"Translation and Commercialization Activity Digest")
        self.assertEqual(d["summary"],"Latest business intelligence on regional intellectual property development, translation and commercialization activity.  Quarterly digest with weekly updates.")
        self.assertEqual(REPORT_ELIGIBILITY["ip"],("Ecosystem Partner","Gold Partner","Platinum Partner","Titanium Partner"))
        self.assertIn("Gold, Platinum &amp; Titanium Partners",eligibility_label(d))
        self.assertIn("Ecosystem Partners",eligibility_label(d))
        validate_ip(d["ip"])
        html=render_ip(d["ip"])
        self.assertIn("Emerging Translation &amp; Commercialization Opportunities",html)
        self.assertIn("MiPeptoids",html)
        self.assertGreaterEqual(html.count('<details class="ip-section">'),5)
        self.assertNotIn('<details class="ip-section" open',html)
        self.assertIn("Mill Mountain Technologies",html)
        self.assertIn("GE Vernova",html)
        self.assertIn("id=\"ip-patent-geo\"",html)
        self.assertIn("not a geographic census",html.lower())
        self.assertIn("id=\"ip-service\"",html)
        self.assertEqual(html.count('class="ip-project"'),len(d["ip"]["projects"]))
        self.assertTrue(any(r["status"]=="pending" for r in sources_for("ip",d)))
        self.assertIn(health_status("ip",d,sources_for("ip",d)),{"partial","failed"})
    def test_snapshot_window_and_dedup(self):
        d=make_issue("2026-12-24")["ip"]
        validate_ip(d)
        self.assertTrue(all(d["cutoff"]<=r["date"]<=d["as_of"] for r in d["projects"]))
        self.assertEqual(len(d["patents"]),25)
        self.assertTrue(any(r["stage"]=="Phase III" for r in d["projects"]))
        self.assertEqual(len({r["id"] for r in d["projects"]}),len(d["projects"]))

class BulkTests(unittest.TestCase):
    def test_xml_local_inventor_outside_assignee(self):
        import xml.etree.ElementTree as ET
        from ip_bulk_import import parse,documents
        from io import BytesIO
        doc=b'''<?xml version="1.0"?>\n<us-patent-grant><us-bibliographic-data-grant><publication-reference><document-id><country>US</country><doc-number>12345678</doc-number><kind>B2</kind><date>20261222</date></document-id></publication-reference><invention-title>Test device</invention-title><us-parties><inventors><inventor><addressbook><first-name>Test</first-name><last-name>Inventor</last-name><address><city>Roanoke</city><state>VA</state><country>US</country></address></addressbook></inventor></inventors></us-parties><assignees><assignee><addressbook><orgname>Test Corp</orgname><address><city>Boston</city><state>MA</state><country>US</country></address></addressbook></assignee></assignees></us-bibliographic-data-grant></us-patent-grant>\n'''
        r=parse(ET.fromstring(doc))
        self.assertEqual(r["geo_type"],"Regional inventor")
        self.assertEqual(r["organization"],"Test Corp")
        self.assertEqual(len(list(documents(BytesIO(doc+doc)))),2)
        self.assertIsNone(parse(ET.fromstring(doc.replace(b"<state>VA</state>",b"<state>NC</state>"))))

class CollectorTests(unittest.TestCase):
    def test_coverage_and_failure_retention(self):
        from ip_collect import collect,region
        self.assertEqual(region("Roanoke","VA","51770"),"county FIPS")
        self.assertEqual(region("Roanoke","NC"),"")
        self.assertEqual(region("Roanoke","VA","51001"),"")
        def fail(a,b): raise ValueError("private details")
        old={"nih":{"records":[{"id":"test"}],"last_success":"2026-12-20"}}
        r=collect("2026-12-24",old,{"nih":fail,"nsf":lambda a,b:([],0)})
        self.assertEqual(r["nih"]["records"],old["nih"]["records"])
        self.assertEqual(r["nih"]["last_success"],"2026-12-20")
        self.assertEqual(r["nsf"]["status"],"collected")
    def test_dashboard(self):
        d=make_issue("2026-12-24")["ip"]
        self.assertEqual(d["analytics"]["quarter"],"2026 Q4")
        self.assertEqual(d["analytics"]["grants"],4)
        self.assertEqual(d["analytics"]["applications"],4)
        h=render_ip(d)
        for word in ("Suggestions for engagement","Legal Professionals","General business recommendations","Executive recommendation","Patent activity by quarter"):
            self.assertIn(word,h)
    def test_patentsview_geography(self):
        import tempfile
        from pathlib import Path
        from ip_patentsview import import_tables
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t)
            for prefix,idkey,table,datekey,titlekey in (
                ("g","patent_id","g_patent","patent_date","patent_title"),
                ("pg","pgpub_id","pg_published_application","published_date","application_title")):
                def write(name,content): (folder/(name+".tsv")).write_text(content)
                write(prefix+"_location_disambiguated","location_id\tcounty_fips\tstate\tcity\n1\t51770\tVA\tRoanoke\n2\t51001\tVA\tAccomac\n")
                write(prefix+"_inventor_disambiguated",idkey+"\tlocation_id\tdisambig_inventor_name_first\tdisambig_inventor_name_last\n123\t1\tTest\tInventor\n456\t2\tOther\tInventor\n")
                write(prefix+"_assignee_disambiguated",idkey+"\tlocation_id\tdisambig_assignee_organization\n123\t2\tOutside company\n")
                write(table,idkey+"\t"+datekey+"\t"+titlekey+"\n123\t2026-11-01\tTest device\n456\t2026-11-02\tElsewhere\n789\t2026-11-02\tNational\n")
            d=import_tables(folder,"2026-10-01","2026-12-24")
            self.assertEqual(len(d["patents"]),2)
            self.assertEqual(d["patents"][0]["organization"],"Outside company")
            self.assertEqual(d["patentsview"]["coverage"][0]["quarters"]["2026 Q4"],{"region2":1,"virginia":2,"national":3})
    def test_weekly_refresh_without_patent_credentials(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import ip_refresh
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/"ip").mkdir();(root/"issues").mkdir()
            weekly=root/"ip/weekly.json"
            ip_refresh.atomic_json(weekly,{"status":"collected","last_success":"2026-12-21","patents":[{"date":"2026-12-21","id":"test"}]})
            collected={"nih":{"status":"collected","records":[]},"nsf":{"status":"collected","records":[]}}
            with patch.dict("os.environ",{"USPTO_API_KEY":""}), patch.object(ip_refresh,"ROOT",root), patch.object(ip_refresh,"STATE",root/"ip/research.json"), patch.object(ip_refresh,"collect",return_value=collected), patch.object(ip_refresh,"make_issue",side_effect=lambda day,bulk:{"ip":bulk}), patch.object(ip_refresh,"refresh") as odp:
                self.assertTrue(ip_refresh.run("2026-12-28",root/"cache"))
                odp.assert_not_called()
            state=ip_refresh.read(weekly)
            self.assertEqual(state["status"],"permission_required")
            self.assertEqual(state["last_success"],"2026-12-21")
            self.assertEqual(len(state["patents"]),1)
            self.assertTrue((root/"issues/2026-12-28-ip.json").exists())

class NSFWindowTests(unittest.TestCase):
    @staticmethod
    def award(id,day,city="Roanoke"):
        return {"id":str(id),"startDate":day,"awardeeStateCode":"VA","awardeeCity":city,"awardeeName":"Fixture University","title":"Fixture award","estimatedTotalAmt":1000}

    @staticmethod
    def page(rows,total=None,offset=0):
        return {"response":{"award":rows,"metadata":{"offset":offset,"rpp":250,"totalCount":len(rows) if total is None else total}}}

    def test_complete_window_uses_zero_offset_and_start_dates(self):
        from ip_collect import nsf
        from urllib.parse import parse_qs,urlsplit
        rows=[self.award(n,"12/01/2026", "Roanoke" if n%2 else "Richmond") for n in range(212)]
        calls=[]
        def fetch(url):
            q=parse_qs(urlsplit(url).query);calls.append(q)
            self.assertEqual(q["offset"],["0"])
            self.assertEqual(q["rpp"],["250"])
            self.assertEqual(q["startDateStart"],["12/01/2026"])
            self.assertEqual(q["startDateEnd"],["12/31/2026"])
            self.assertNotIn("dateStart",q)
            return self.page(rows)
        result,count=nsf("2026-12-01","2026-12-31",fetch)
        self.assertEqual(count,212)
        self.assertEqual(len(result),106)
        self.assertEqual(len(calls),1)

    def test_split_over_capacity_never_pages_between_tied_dates(self):
        from ip_collect import nsf
        from urllib.parse import parse_qs,urlsplit
        calls=[]
        left=[self.award(n,"12/01/2026") for n in range(160)]
        right=[self.award(n,"12/02/2026") for n in range(160,320)]
        def fetch(url):
            q=parse_qs(urlsplit(url).query)
            lo,hi=q["startDateStart"][0],q["startDateEnd"][0]
            calls.append((lo,hi))
            self.assertEqual(q["offset"],["0"])
            if lo!=hi: return self.page((left+right)[:250],320)
            return self.page(left if lo=="12/01/2026" else right)
        result,count=nsf("2026-12-01","2026-12-02",fetch)
        self.assertEqual((len(result),count),(320,320))
        self.assertEqual(calls,[("12/01/2026","12/02/2026"),("12/01/2026","12/01/2026"),("12/02/2026","12/02/2026")])

    def test_reject_incomplete_duplicate_wrong_scope_and_service_error(self):
        from ip_collect import nsf, NSFIntegrityError
        r=self.award(1,"12/01/2026")
        invalid=[self.page([r],2),self.page([r,r]),self.page([self.award(1,"12/02/2026")]),self.page([r],offset=1),{"response":{"award":[],"metadata":{"offset":0,"totalCount":0},"notification":[{"notificationType":"FATAL"}]}}]
        for response in invalid:
            with self.subTest(response=response):
                with self.assertRaises(NSFIntegrityError):
                    nsf("2026-12-01","2026-12-01",lambda _:response)
        self.assertEqual(nsf("2026-12-01","2026-12-01",lambda _:self.page([])),([],0))
