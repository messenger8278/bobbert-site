import unittest
from build import read_issues, REPORT_ELIGIBILITY, eligibility_label
from ip_view import render_ip, validate_ip
from ip_prepare import make_issue
from admin_view import sources_for, health_status
class IPTests(unittest.TestCase):
    def test_demo(self):
        d=next(i for _,_,i in read_issues() if i.get("report_type")=="ip")
        self.assertEqual(d["source_health"],"partial")
        self.assertEqual(d["title"],"Translation and Commercialization Activity Digest")
        self.assertEqual(d["summary"],"Latest business intelligence on regional intellectual property development, translation and commercialization activity.  Quarterly digest with weekly updates.")
        self.assertEqual(REPORT_ELIGIBILITY["ip"],("Gold Partner","Platinum Partner","Titanium Partner"))
        self.assertIn("Gold, Platinum &amp; Titanium Partners",eligibility_label(d))
        validate_ip(d["ip"])
        html=render_ip(d["ip"])
        self.assertIn("Emerging Translation &amp; Commercialization Opportunities",html)
        self.assertIn("MiPeptoids",html)
        self.assertEqual(html.count('<details class="ip-section">'),2)
        self.assertNotIn('<details class="ip-section" open',html)
        self.assertIn("Mill Mountain Technologies",html)
        self.assertIn("GE Vernova",html)
        self.assertIn("id=\"ip-patent-geo\"",html)
        self.assertIn("not a geographic census",html.lower())
        self.assertIn("id=\"ip-service\"",html)
        self.assertEqual(html.count('class="ip-project"'),len(d["ip"]["projects"]))
        self.assertTrue(any(r["status"]=="pending" for r in sources_for("ip",d)))
        self.assertEqual(health_status("ip",d,sources_for("ip",d)),"partial")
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
