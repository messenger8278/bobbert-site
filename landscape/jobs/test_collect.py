import csv
import json
from pathlib import Path
import tempfile
import unittest
from collect import DOM, schemas, detail, downtown, dedup, record, region, write_report, collect_source, job_table, lyh_cards, chamber_cards

SOURCES={s["id"]:s for s in json.loads(Path(__file__).with_name("sources.json").read_text())}

class Tests(unittest.TestCase):
    def test_sources(self):
        self.assertEqual(len(SOURCES),15)
        self.assertEqual(sum(s["mode"]=="directory" for s in SOURCES.values()),5)

    def test_new_adapters(self):
        html = """<table><tr><th>Job Title</th><th>Company</th><th>Location</th><th>Date</th></tr><tr><td><a href="https://jobseq.eqsuite.com/job/123">Engineer</a></td><td>Example</td><td>123 Main Street, Lynchburg, VA 24501</td><td>2026-12-16</td></tr></table>"""
        rows=job_table(SOURCES["lynchburg-eda"],SOURCES["lynchburg-eda"]["url"],DOM(html).root)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["locality"],"Lynchburg")
        cards='<h2>Engineer</h2><h3>Example - Bedford, VA 24523</h3><p>Details</p><a href="https://www.indeed.com/viewjob?jk=123">Learn More</a>'
        rows=lyh_cards(SOURCES["say-yes-lyh"],SOURCES["say-yes-lyh"]["url"],DOM(cards).root)
        self.assertEqual(rows[0]["locality"],"Bedford")
        chamber='<div><p>Posted 12/17/2026</p><h5><a href="/jobs/info/engineer-1">Engineer</a></h5><p>Work location: Lynchburg, VA</p><a href="/list/member/example-3">Example</a></div>'
        rows=chamber_cards(SOURCES["lynchburg-alliance"],SOURCES["lynchburg-alliance"]["url"],DOM(chamber).root)
        self.assertEqual(rows[0]["locality"],"Lynchburg")
        self.assertEqual(rows[0]["employer"],"Example")

    def test_region(self):
        self.assertEqual(region("Blacksburg, VA"),"Montgomery")
        self.assertEqual(region("Roanoke, VA"),"Roanoke (city/county unresolved)")
        self.assertEqual(region("Lynchburg, Virginia"),"Lynchburg")
        self.assertTrue(region("Newport News, VA").startswith("Review"))
        self.assertTrue(region("Salem, OR").startswith("Review"))
        self.assertTrue(region("Remote").startswith("Review"))

    def test_schema(self):
        fixture='''<script type="application/ld+json">{"@graph":[{"@type":"JobPosting","title":"Engineer","hiringOrganization":{"name":"Example Inc."},"jobLocation":{"address":{"addressLocality":"Blacksburg","addressRegion":"VA"}},"datePosted":"2026-12-07","baseSalary":{"currency":"USD","value":{"minValue":60000,"maxValue":120000,"unitText":"YEAR"}}}]}</script>'''
        rows=detail(SOURCES["rbtc"],"https://jobs.rbtc.tech/job/1/engineer/",DOM(fixture).root)
        self.assertEqual(rows[0]["salary"],"USD 60000–120000 YEAR")
        self.assertEqual(rows[0]["locality"],"Montgomery")

    def test_vtcrc(self):
        fixture="<h1>Mechanical Engineer – Example Inc.</h1><p>On-site: Blacksburg, VA</p>"
        r=detail(SOURCES["vtcrc"],"https://www.vtcrc.com/jobs/engineer/",DOM(fixture).root)[0]
        self.assertEqual((r["title"],r["employer"],r["location"]),("Mechanical Engineer","Example Inc.","Blacksburg, VA"))

    def test_vtcrc_location_variants(self):
        for line in ("On-site; Blacksburg, VA", "Blacksburg, Virginia"):
            fixture = f"<h1>Engineer – Example</h1><p>{line}</p><p>This is a Careers position</p><p>Newport News, VA</p>"
            r = detail(SOURCES["vtcrc"], "https://www.vtcrc.com/jobs/test/", DOM(fixture).root)[0]
            self.assertEqual(r["locality"], "Montgomery")
        fixture = "<h1>Engineer – Example</h1><p>This is a Careers position</p><p>Blacksburg, VA</p>"
        self.assertEqual(detail(SOURCES["vtcrc"], "https://www.vtcrc.com/jobs/test/", DOM(fixture).root)[0]["location"], "")

    def test_restricted_sources_are_not_fetched(self):
        class NoFetch:
            def get(self, url): self.fail("Should not fetch restricted source")
        for sid in ("roanoke-chamber", "roanoke-times"):
            rows,status,message = collect_source(SOURCES[sid], NoFetch(), 5, 10)
            self.assertEqual(status,"permission_required")
            self.assertEqual(rows, [])

    def test_downtown(self):
        fixture="<main><h3>Cook</h3><p>Employer: Example Cafe</p><p>Position: Cook</p><h3>Assistant</h3><p>Employer: Shop</p><p>Position: Assistant</p></main>"
        rows=downtown(SOURCES["downtown-roanoke"],SOURCES["downtown-roanoke"]["url"],DOM(fixture).root)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]["employer"],"Example Cafe")
        self.assertNotEqual(rows[0]["id"],rows[1]["id"])

    def test_dedup_sources(self):
        a=record(SOURCES["rbtc"],"https://jobs.rbtc.tech/job/1/",title="Engineer",employer="Example Inc.",location="Blacksburg, VA")
        b=record(SOURCES["vtcrc"],"https://www.vtcrc.com/jobs/engineer/",title="Engineer",employer="Example",location="Blacksburg, Virginia")
        c=record(SOURCES["rbtc"],"https://jobs.rbtc.tech/job/2/",title="Engineer",employer="Example Inc.",location="Blacksburg, VA")
        rows=dedup([a,b,c])
        self.assertEqual(len(rows),2)
        self.assertEqual(len(rows[0]["sources"]),2)

    def test_failed_source(self):
        class NoFetch:
            def get(self,url): raise RuntimeError("no network")
        rows,status,message=collect_source(SOURCES["rbtc"],NoFetch(),5,10)
        self.assertEqual(rows,[])
        self.assertEqual(status,"needs_review")
        self.assertIn("no network",message)

    def test_report(self):
        job=record(SOURCES["rbtc"],"https://jobs.rbtc.tech/job/1/",title="Engineer",employer="Example",location="Blacksburg, Virginia")
        coverage=[dict(name="Test source",url="https://example.com",status="feed_required",count=None,message="No access")]
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)
            write_report(path,dict(collected_at="2026-12-21",jobs=[job],coverage=coverage))
            self.assertIn("1 geographically matched", (path/"report.md").read_text())
            self.assertIn("| feed_required | — |", (path/"report.md").read_text())
            with (path/"jobs.csv").open() as f:
                self.assertEqual(len(list(csv.DictReader(f))),1)
            self.assertEqual(json.loads((path/"jobs.json").read_text())["jobs"][0]["title"],"Engineer")

if __name__=="__main__": unittest.main()
