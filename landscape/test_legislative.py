import json
from html.parser import HTMLParser
from pathlib import Path
import unittest
from build import read_issues

class Archive(HTMLParser):
    def __init__(self):
        super().__init__()
        self.current=None
        self.cards={}
        self.hidden_archive=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="ol":
            self.current=a.get("id")
            if self.current=="archived-reports":
                self.hidden_archive="hidden" in a
        if tag=="li" and a.get("data-type")=="legislative":
            self.cards.setdefault(self.current,[]).append(a["data-date"])

class LegislativeTests(unittest.TestCase):
    def test_backfill_archive_and_feeds(self):
        root=Path(__file__).parent.parent/"public"/"landscape-reports"
        parser=Archive()
        parser.feed((root/"index.html").read_text())
        dates=[day.isoformat() for day,_,issue in read_issues() if issue.get("report_type")=="legislative"]
        self.assertEqual(parser.cards["executive-reports"], dates[:1])
        self.assertEqual(parser.cards["archived-reports"], dates[1:])
        self.assertFalse(parser.cards.get("latest-reports"))
        self.assertTrue(parser.hidden_archive)
        self.assertIn("Latest Executive Briefings",(root/"index.html").read_text())
        self.assertIn("RBTC actively advocates for a Region 2 business environment",(root/"index.html").read_text())
        self.assertNotIn("legislative", (root/"feed.json").read_text().lower())
        self.assertNotIn("legislative intelligence", (root/"rss.xml").read_text().lower())
        for d,slug,issue in read_issues():
            if issue.get("report_type")=="legislative":
                page=(root/slug/"index.html").read_text()
                self.assertIn("Ecosystem Partners",page)
                self.assertIn(issue["headline"],page)
                self.assertIn("Historical snapshot", page)
                self.assertNotIn("two capitols",page.lower())
                self.assertNotIn("two capitals",page.lower())
                self.assertNotIn("2capconsulting",page.lower())
                self.assertNotIn("About this briefing",page)
                self.assertNotIn("list-manage.com",page)
                from html import escape
                for item in issue["items"]:
                    for link in item.get("public_links", []):
                        self.assertIn('href="' + escape(link["url"], quote=True) + '"', page)
                        self.assertIn(escape(link["name"]),page)

if __name__=="__main__": unittest.main()
