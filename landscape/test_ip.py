import unittest
from build import read_issues
from ip_view import render_ip, validate_ip
from ip_prepare import make_issue
from admin_view import sources_for, health_status
class IPTests(unittest.TestCase):
    def test_demo(self):
        d=next(i for _,_,i in read_issues() if i.get("report_type")=="ip")
        self.assertEqual(d["source_health"],"partial")
        validate_ip(d["ip"])
        html=render_ip(d["ip"])
        self.assertIn("Emerging Client &amp; Project Opportunities",html)
        self.assertIn("MiPeptoids",html)
        self.assertIn("not a geographic census",html.lower())
        self.assertIn("id=\"ip-service\"",html)
        self.assertEqual(html.count('class="ip-project"'),len(d["ip"]["projects"]))
        self.assertTrue(any(r["status"]=="pending" for r in sources_for("ip",d)))
        self.assertEqual(health_status("ip",d,sources_for("ip",d)),"partial")
    def test_snapshot_window_and_dedup(self):
        d=make_issue("2026-12-24")["ip"]
        validate_ip(d)
        self.assertTrue(all(d["cutoff"]<=r["date"]<=d["as_of"] for r in d["projects"]))
        self.assertEqual(len(d["patents"]),5)
        self.assertTrue(any(r["stage"]=="Phase III" for r in d["projects"]))
        self.assertEqual(len({r["id"] for r in d["projects"]}),len(d["projects"]))
