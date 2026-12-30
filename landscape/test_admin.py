import unittest
from build import read_issues, report_type
from admin_view import render_admin, sources_for, report_status

class AdminTests(unittest.TestCase):
    def test_all_reports_and_real_job_inventory(self):
        issues = read_issues()
        result = render_admin(issues, report_type)
        self.assertEqual(result.count('class="admin-report"'), 11)
        job = next(i for _, _, i in issues if report_type(i) == "employment")
        rows = sources_for("employment", job)
        self.assertEqual(len(rows), len(job["employment"]["coverage"]))
        for row in rows:
            self.assertIn(row["url"], result.replace("&amp;", "&"))
        self.assertEqual(report_status("employment",job,rows), "partial")
        self.assertIn("Feed required",result)
        self.assertIn("Permission required",result)
        self.assertNotIn("2capconsulting", result.lower())
        self.assertNotIn("source_publisher", result)
    def test_automation_monitor(self):
        html=render_admin(read_issues(),report_type)
        self.assertIn("Automation Health",html)
        self.assertIn('id="admin-automation-sbir"',html)
        self.assertIn('id="admin-automation-ip" data-workflow="landscape-ip.yml"',html)
        self.assertIn("Monday · 15:30 UTC",html)
        self.assertEqual(html.count('class="automation-diagnostics"'),2)
        self.assertEqual(html.count('>Schedule confirmed</span>'),5)
        self.assertIn("Manual by design",html)
        self.assertIn("GitHub Actions history",html)
        self.assertIn("automation.js?v=3",html)
        self.assertNotIn("Automation_92c0",html)

    def test_zero_count_is_not_failure(self):
        issue={"employment":{"coverage":[{"id":"x","name":"Example","url":"https://example.com","status":"imported","count":0}]}}
        rows=sources_for("employment",issue)
        self.assertEqual(rows[0]["count"],0)
        self.assertEqual(report_status("employment",issue,rows),"collected")


class FreshnessAdminTests(unittest.TestCase):
    def test_config_and_health(self):
        from admin_view import POLICIES, health_status
        self.assertEqual(POLICIES["nofo"][3:], (8,16,False))
        self.assertEqual(POLICIES["ip"][3:], (8,16,False))
        self.assertEqual(POLICIES["formations"][3:], (32,64,True))
        self.assertEqual(POLICIES["qcew"][3:], (32,64,True))
        self.assertEqual(POLICIES["legislative"][3:], (0,0,False))
        issues = read_issues()
        events = next(i for _,_,i in issues if report_type(i)=="events")
        self.assertEqual(health_status("events", events, sources_for("events",events)), "healthy")
        self.assertEqual(sources_for("events",events)[0]["status"], "healthy")
        self.assertEqual(health_status("events", {"event_coverage":{"novi":{"status":"failed"}}}, []), "failed")
        output = render_admin(issues,report_type)
        self.assertEqual(output.count("Last Published Edition"), 11)
        self.assertNotIn("Not instrumented", output)
        self.assertNotIn("Open latest report", output)
        self.assertIn("Rollup dependencies", output)
        self.assertIn('data-kind="executive" data-health="rollup_summary" data-tone="good"',output)
        self.assertIn('<span class="admin-badge good">Rollup</span>',output)
        self.assertNotIn('>Dependency warning</span>',output)
        self.assertIn("Publication frequency follows the legislative calendar", output)
    def test_investor_digest_operations(self):
        from admin_view import health_status
        issues=read_issues()
        issue=next(i for _,_,i in issues if report_type(i)=="capital")
        rows=sources_for("capital",issue)
        html=render_admin(issues,report_type)
        self.assertIn('data-kind="capital" data-health="partial" data-tone="warning"',html)
        self.assertIn("Investor Digest operations",html)
        self.assertIn("2021 Q4–2026 Q3 · 20 quarters",html)
        self.assertIn("2,968 / 3,727 (79.6%) · 759 unresolved",html)
        self.assertIn("55 statewide / 0 Region 2 eligible offerings",html)
        self.assertIn("1 yr (default)",html)
        self.assertIn("No collection, publication or recurring job is recorded",html)
        self.assertEqual(health_status("capital",{**issue,"source_health":"healthy"},rows),"partial")
        self.assertEqual(health_status("capital",issue,[*rows,{"status":"failed"}]),"failed")

    def test_rollup_checks_latest_included_per_family(self):
        from admin_view import executive_dependencies, dependency_status
        issues = read_issues()
        by_slug = {slug:(day,slug,i) for day,slug,i in issues}
        executive = next(i for _,_,i in issues if report_type(i)=="executive")
        deps = executive_dependencies(executive,by_slug,report_type)
        self.assertEqual(len(deps),7)
        self.assertEqual(next(d for d in deps if d[0]=="formations")[2],"2026-12-15")
        self.assertEqual(dependency_status(deps),"dependency_warning")
        self.assertEqual(dependency_status([("formations","Business Formation","2026-12-15","x","healthy"),("legislative","Policy","2026-12-18","y","as_needed")]),"healthy")

if __name__ == "__main__":
    unittest.main()
