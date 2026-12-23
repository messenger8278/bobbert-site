import unittest
from build import read_issues, report_type
from admin_view import render_admin, sources_for, report_status

class AdminTests(unittest.TestCase):
    def test_all_reports_and_real_job_inventory(self):
        issues = read_issues()
        result = render_admin(issues, report_type)
        self.assertEqual(result.count('<details class="admin-report"'), 8)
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
    def test_zero_count_is_not_failure(self):
        issue={"employment":{"coverage":[{"id":"x","name":"Example","url":"https://example.com","status":"imported","count":0}]}}
        rows=sources_for("employment",issue)
        self.assertEqual(rows[0]["count"],0)
        self.assertEqual(report_status("employment",issue,rows),"collected")

if __name__ == "__main__":
    unittest.main()
