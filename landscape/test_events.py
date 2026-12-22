from datetime import date
from pathlib import Path
from unittest import TestCase
from event_view import render_events, validate_events
from build import read_issues

class EventsTests(TestCase):
    def test_report(self):
        root = Path(__file__).parent.parent / "public" / "landscape-reports"
        day, slug, issue = next(x for x in read_issues() if x[2].get("report_type") == "events")
        html = (root / slug / "index.html").read_text()
        index = (root / "index.html").read_text()
        self.assertIn('data-type="events"', index)
        self.assertLess(index.index('id="executive-heading"'), index.index('id="events-heading"'))
        self.assertLess(index.index('id="events-heading"'), index.index('id="latest-heading"'))
        event_section = index.split('id="event-reports"', 1)[1].split("</ol>", 1)[0]
        self.assertIn('data-type="events"', event_section)
        self.assertIn(issue["summary"], index)
        self.assertIn("Upcoming events", html)
        self.assertIn("Six-week outlook", html)
        self.assertIn("2 additional dated event(s)", html)
        self.assertNotIn("VWCC STEM Day", html)
        self.assertNotIn("GO Virginia Council Meeting and Event", html)
        for event in issue["events"]:
            if event.get("source_kind") == "novi":
                self.assertIn(event["source"], html)
        for feed in ("feed.json", "rss.xml"):
            self.assertNotIn(slug, (root / feed).read_text())

    def test_empty_and_dates(self):
        self.assertIn("No events recorded", render_events([], date(2026, 12, 22)))
        _, _, issue = next(x for x in read_issues() if x[2].get("report_type") == "events")
        later = render_events(issue["events"], date(2027, 3, 4))
        self.assertLess(later.index("VWCC STEM Day"), later.index("GO Virginia Council Meeting and Event"))
        self.assertIn("Tentative", later)
        self.assertNotIn("Equisira Innovation Challenge", later)
        with self.assertRaises(ValueError):
            validate_events(issue["events"] + issue["events"])
