import unittest
from build import read_issues, report_type
from admin_view import sources_for, render_admin
from source_monitor import registry, day_stamp

class SourceMonitorTests(unittest.TestCase):
    def setUp(self):
        self.issues=read_issues()
        self.rows={row["key"]:row for row in registry(self.issues,report_type,sources_for)}

    def test_provider_dedup_and_reports(self):
        vipc=self.rows["vipc"]
        self.assertEqual(set(vipc["reports"]),{"nofo","startup"})
        self.assertGreaterEqual(len(vipc["links"]),2)
        self.assertEqual(vipc["health"],"unverified")
        self.assertEqual(vipc["success"],"")
        bls=self.rows["bls-qcew"]
        self.assertEqual(bls["health"],"healthy")
        self.assertEqual(bls["policy"],"monthly")
        self.assertGreaterEqual(len(bls["links"]),6)
        self.assertTrue(bls["success"])

    def test_job_coverage_and_no_false_success(self):
        r=self.rows["jobs:https://jobs.rbtc.tech/jobs"]
        self.assertEqual(r["health"],"partial")
        self.assertTrue(r["success"])
        self.assertEqual(r["policy"],"weekly")
        f=self.rows["jobs:https://jobs.get2knownoke.com/jobs"]
        self.assertEqual(f["health"],"feed_required")
        self.assertFalse(f["success"])
        self.assertFalse(f["attempt"])
        d=self.rows["jobs:https://newrivervalleyva.org/work/jobs"]
        self.assertEqual(d["policy"],"unscheduled")
        self.assertFalse(d["success"])

    def test_calendar_and_private_source_exemption(self):
        self.assertEqual(self.rows["novi-calendar"]["health"],"healthy")
        self.assertEqual(self.rows["novi-calendar"]["method"],"Read-only API")
        self.assertEqual(self.rows["legislative-email"]["policy"],"as_needed")
        self.assertEqual(day_stamp("2026-12-23T02:00:00Z"),"2026-12-22")

    def test_capital_sources(self):
        sec=self.rows["sec-form-d"]
        census=self.rows["census-geocoder"]
        self.assertEqual(sec["reports"],["capital"])
        self.assertEqual(sec["health"],"healthy")
        self.assertEqual(sec["policy"],"quarterly")
        self.assertEqual(census["health"],"partial")
        latest=next(i["capital"] for _,_,i in self.issues if report_type(i)=="capital")
        self.assertEqual(census["count"],latest["matched"])
        self.assertTrue(census["success"])
        edgar=self.rows["sec-edgar"]
        self.assertEqual(edgar["reports"],["capital"])
        self.assertEqual(edgar["health"],"pending")
        self.assertEqual(edgar["policy"],"weekly_planned")
        self.assertEqual(edgar["attempt"],"")
        self.assertEqual(edgar["success"],"")
        self.assertIsNone(edgar["count"])
        dictionary=self.rows["sec-form-d-dictionary"]
        self.assertEqual(dictionary["health"],"reference")
        self.assertEqual(dictionary["policy"],"unscheduled")
        self.assertFalse(dictionary["success"])
        tiger=self.rows["census-tigerweb"]
        self.assertEqual(set(tiger["reports"]),{"capital","formations"})
        self.assertEqual(tiger["health"],"reference")
        self.assertEqual(tiger["count"],18)
        self.assertFalse(tiger["success"])
        self.assertEqual(len([r for r in self.rows.values() if "capital" in r["reports"]]),5)


    def test_sbir_sources_and_health(self):
        issue=next(i for _,_,i in self.issues if report_type(i)=="sbir")
        rows=sources_for("sbir",issue)
        names={r["name"]:r for r in rows}
        for name in ("SBA SBIR/STTR awards","USAspending SBIR supplement","SBIR Census county match","Census ZCTA county relationship"):
            self.assertIn(name,names)
            self.assertIn("sbir",self.rows["sbir:"+name]["reports"])
        for name in ("SBA award data dictionary","GO Virginia Region 2 definition","SBIR/STTR reauthorization law","Congressional Research Service: authorization lapse"):
            self.assertEqual(self.rows["sbir:"+name]["health"],"reference")
            self.assertEqual(self.rows["sbir:"+name]["policy"],"unscheduled")
        for name in ("NIH RePORTER supplement","NSF award supplement","Virginia SCC business registrations","RBTC / RAMP company records"):
            self.assertEqual(self.rows["sbir:"+name]["health"],"pending")
        self.assertIn("SBIR | STTR Tracker operations",render_admin(self.issues,report_type))
        from admin_view import health_status
        from source_monitor import normalize
        self.assertEqual(health_status("sbir",issue,[*rows,{"status":"failed"}]),"failed")
        failed=dict(names["USAspending SBIR supplement"],status="failed",checked="2026-12-28",last_success="2026-12-24")
        obs=normalize("sbir",issue,failed)
        self.assertEqual(obs["attempt"],"2026-12-28")
        self.assertEqual(obs["success"],"2026-12-24")

    def test_ip_source_registry_and_retained_success(self):
        from source_monitor import normalize
        from admin_view import health_status
        issue=next(i for _,_,i in self.issues if report_type(i)=="ip")
        rows=sources_for("ip",issue)
        for name in ("NIH RePORTER","NSF Award Search","USPTO Open Data Portal"):
            row=self.rows["ip:"+name]
            self.assertEqual(row["reports"],["ip"])
            self.assertEqual(row["policy"],"weekly")
        failed=dict(next(r for r in rows if r["name"]=="NIH RePORTER"),status="failed",checked="2026-12-28",last_success="2026-12-21")
        obs=normalize("ip",issue,failed)
        self.assertEqual(obs["attempt"],"2026-12-28")
        self.assertEqual(obs["success"],"2026-12-21")
        self.assertEqual(health_status("ip",issue,[*rows,failed]),"failed")

    def test_render(self):
        html=render_admin(self.issues,report_type)
        self.assertIn("Used in Reports",html)
        self.assertIn('data-key="sec-edgar" data-date="" data-stale="-1" data-rotten="-1"',html)
        self.assertIn("Weekly (planned)",html)
        self.assertIn("Not implemented",html)
        self.assertIn('href="#admin-report-employment"',html)
        self.assertEqual(html.count('class="admin-source-row"'),len(self.rows))
        self.assertEqual(html.count('class="admin-source-detail"'),len(self.rows))
        self.assertNotIn("2capconsulting",html.lower())
        self.assertIn('<span class="admin-badge good">Rollup</span>',html)

if __name__ == "__main__":
    unittest.main()
