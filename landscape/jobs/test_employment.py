import unittest
from prepare_issue import issue_from_snapshot
from employment_view import render_employment, salary

def fixture():
    return {
        "collected_at":"2026-12-22T02:02:07+00:00",
        "coverage":[{"id":"rbtc","name":"RBTC","url":"https://example.org/jobs","status":"partial","count":1,"message":"private error"},
                    {"id":"other","name":"Other","url":"https://example.org/other","status":"feed_required","count":None}],
        "jobs":[{"id":"abc","title":"Engineer <test>","employer":"Example","location":"Blacksburg, VA","locality":"Montgomery","posted":"2026-12-07","salary":"USD 25.00–30.00 HOUR","job_type":"FULL_TIME","private_note":"private","sources":[{"id":"rbtc","name":"RBTC","url":"https://example.org/job/abc"}]}]
    }

class EmploymentTests(unittest.TestCase):
    def test_public_whitelist_and_baseline(self):
        issue=issue_from_snapshot(fixture())
        self.assertEqual(issue["report_type"],"employment")
        self.assertEqual(issue["title"],"Aggregated Regional Employment Opportunities")
        self.assertTrue(issue["summary"].startswith("An aggregated report of job opportunities posted on regional job boards."))
        self.assertNotIn("private_note",issue["employment"]["postings"][0])
        self.assertNotIn("message",issue["employment"]["coverage"][0])
        html=render_employment(issue["employment"])
        self.assertIn("Engineer &lt;test&gt;",html)
        self.assertIn("December 21, 2026 at 09:02 PM ET",html)
        self.assertIn("Feed needed",html)
        self.assertIn("not verified open vacancies",html)
        self.assertIn("$25.00–$30.00/hr",html)

    def test_failed_run_is_not_published(self):
        data=fixture()
        data["jobs"]=[]
        with self.assertRaises(ValueError): issue_from_snapshot(data)

    def test_unknown_location_withheld(self):
        data=fixture()
        job=dict(data["jobs"][0],id="different",locality="Review – location unverified")
        data["jobs"].append(job)
        issue=issue_from_snapshot(data)
        self.assertEqual(len(issue["employment"]["postings"]),1)
        self.assertEqual(issue["employment"]["withheld_location_review"],1)

    def test_bad_source_rejected(self):
        data=fixture()
        data["jobs"][0]["sources"][0]["url"]="javascript:alert(1)"
        with self.assertRaises(ValueError): issue_from_snapshot(data)

    def test_salary(self):
        self.assertEqual(salary("USD 60000–120000 YEAR"),"$60,000–$120,000/yr")
        self.assertEqual(salary(""),"—")

if __name__=="__main__": unittest.main()
