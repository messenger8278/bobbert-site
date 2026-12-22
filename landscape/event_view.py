"""Render reviewed partner events without publishing raw staff discussions."""
from datetime import date, timedelta
from html import escape
from urllib.parse import urlsplit

CHANNEL = "https://rbia-rbtc.slack.com/archives/C0BPU68CMEK"

def validate_events(events):
    seen = set()
    for event in events:
        for key in ("id", "title", "organizer", "location", "date_status", "time", "support", "summary", "source"):
            if not isinstance(event.get(key), str) or not event[key].strip():
                raise ValueError(f"Missing event field: {key}")
        if event["id"] in seen:
            raise ValueError("Duplicate event")
        seen.add(event["id"])
        if event.get("date") is not None:
            date.fromisoformat(event["date"])
        if event.get("end_date") and (not event.get("date") or date.fromisoformat(event["end_date"]) < date.fromisoformat(event["date"])):
            raise ValueError("Invalid event end date")
        if event["date_status"] not in {"Reported", "Tentative", "TBD", "Listed"}:
            raise ValueError("Invalid date status")
        if (event.get("date") is None) != (event["date_status"] == "TBD"):
            raise ValueError("Date and date status must agree")
        url = urlsplit(event["source"])
        source_kind = event.get("source_kind", "slack")
        if url.scheme != "https" or not (
            (source_kind == "slack" and url.netloc == "rbia-rbtc.slack.com" and url.path.startswith("/archives/C0BPU68CMEK/")) or
            (source_kind == "novi" and url.netloc == "member.rbtc.tech" and url.path.startswith("/events/"))
        ):
            raise ValueError("Invalid event source")
        for additional in event.get("additional_sources", []):
            link = urlsplit(additional)
            if link.scheme != "https" or link.netloc != "rbia-rbtc.slack.com" or not link.path.startswith("/archives/C0BPU68CMEK/"):
                raise ValueError("Invalid additional source")

def render_events(events, issue_date, coverage=None):
    validate_events(events)
    def table(rows, heading):
        content = []
        for e in sorted(rows, key=lambda x: (x.get("date") or "9999-12-31", x["title"])):
            when = date.fromisoformat(e["date"]).strftime("%B %d, %Y") if e.get("date") else "Date TBD"
            source_label = "Novi event / registration" if e.get("source_kind") == "novi" else "Slack discussion"
            links = f'<a href="{escape(e["source"], quote=True)}">{source_label}</a>'
            links += "".join(f' · <a href="{escape(link, quote=True)}">Slack discussion</a>' for link in e.get("additional_sources", []))
            content.append(f'<tr><th scope="row">{escape(when)}<p>{escape(e["date_status"])}</p><p>{escape(e["time"])}</p></th>'
                           f'<td><strong>{escape(e["title"])}</strong><p>{escape(e["summary"])}</p>'
                           f'<p class="sources">{links}</p></td>'
                           f'<td>{escape(e["organizer"])}<p>{escape(e["location"])}</p></td>'
                           f'<td>{escape(e["support"])}</td></tr>')
        if not content:
            return f'<section class="block"><h2>{heading}</h2><p>No events recorded in this edition.</p></section>'
        return (f'<section class="block"><h2>{heading}</h2><div class="table-scroll" role="region" aria-label="{heading}" tabindex="0">'
                '<table><colgroup><col class="timing"><col class="opportunity"><col class="organization"><col class="member"></colgroup>'
                '<thead><tr><th scope="col">Date / time (ET)</th><th scope="col">Event</th><th scope="col">Organizer / location</th><th scope="col">RBTC support</th></tr></thead><tbody>'
                + "".join(content) + '</tbody></table></div></section>')
    horizon = issue_date + timedelta(weeks=6)
    upcoming = [e for e in events if e.get("date") and date.fromisoformat(e["date"]) <= horizon and date.fromisoformat(e.get("end_date") or e["date"]) >= issue_date]
    later = [e for e in events if e.get("date") and date.fromisoformat(e["date"]) > horizon]
    tbd = [e for e in events if not e.get("date")]
    coverage = coverage or {}
    novi = coverage.get("novi", {})
    collected = novi.get("status") == "collected"
    source_details = (f'{novi.get("count", 0)} upcoming Novi listings retrieved {escape(novi.get("checked_at", ""))}.'
                      if collected else (f'{novi.get("count", 0)} Novi listings from the limited signage feed, updated {escape(novi.get("checked_at", ""))}. The existing signage feed is limited to six upcoming events within 60 days; it may omit additional events.' if novi.get("status") == "partial" else "Novi: not yet collected. No Novi event count is implied."))
    window = f"<p>Six-week outlook: {issue_date:%B %d, %Y} through {horizon:%B %d, %Y}.</p>"
    later_note = f"<p>{len(later)} additional dated event(s) tracked beyond this window for future editions.</p>" if later else ""
    return (window + table(upcoming, "Upcoming events") + (table(tbd, "Dates to be confirmed") if tbd else "")
            + later_note
            + f'<section class="block"><h2>Source and coverage</h2><p>Sources: <a href="{CHANNEL}">#partner_events</a> and <a href="https://member.rbtc.tech/events/">Novi / RBTC Events</a>.</p><p>{source_details}</p><p>Slack dates and support reflect staff discussion as of this edition; Novi listings reflect the published event calendar at collection time. Slack access is required for discussion links. A listing does not establish staff attendance.</p></section>')
