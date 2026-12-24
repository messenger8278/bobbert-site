"""Render reviewed issues into the existing Cloudflare static asset directory."""
from datetime import date, timedelta
from email.utils import formatdate
from html import escape
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
from formation_view import render_formations
from employment_view import render_employment, validate_employment
from executive_view import render_executive
from qcew_view import render_qcew, validate_qcew
from event_view import render_events, validate_events
from admin_view import render_admin
from capital_view import render_capital, validate_capital
from ip_view import render_ip, validate_ip
from sbir_view import render_digest as render_sbir, render_tracker, validate_sbir

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT.parent / "public" / "landscape-reports"
BASE = "https://labs.bobbert.com/landscape-reports/"
TITLE = "Landscape Reports"
DESCRIPTION = "Latest market and business intelligence for the Roanoke | Blacksburg region. This information is compiled for the exclusive use of RBTC Members and Partners. For support or consultation with any opportunity identified in these briefings please contact navigator@rbtc.tech."


# Explicit report-level membership eligibility; never infer access for a new type.
MEMBER_CLASSES = (
    "Individual Member", "Investor", "Tech Company", "Ecosystem Partner",
    "Gold Partner", "Platinum Partner", "Titanium Partner",
)
REPORT_ELIGIBILITY = {
    "legislative": ("Ecosystem Partner",),
    "events": None,  # Membership eligibility not yet assigned.
    "startup": MEMBER_CLASSES,
    "employment": MEMBER_CLASSES,
    "qcew": MEMBER_CLASSES,
    "executive": ("Ecosystem Partner", "Gold Partner", "Platinum Partner", "Titanium Partner"),
    "nofo": ("Tech Company", "Ecosystem Partner", "Gold Partner", "Platinum Partner", "Titanium Partner"),
    "capital": ("Investor", "Ecosystem Partner"),
    "ip": ("Ecosystem Partner", "Gold Partner", "Platinum Partner", "Titanium Partner"),
    "sbir": None,  # Eligibility to be confirmed before membership gating.
    "formations": ("Investor", "Ecosystem Partner", "Gold Partner", "Platinum Partner", "Titanium Partner"),
}


def report_type(issue):
    explicit = issue.get("report_type")
    if explicit:
        return explicit
    title = issue["title"]
    if title.startswith("Virginia Startup Briefing"):
        return "startup"
    if title.startswith("Virginia NOFO Briefing"):
        return "nofo"
    if title.startswith("Region 2 Business Formation Briefing"):
        return "formations"
    return None


def eligibility_label(issue):
    classes = REPORT_ELIGIBILITY.get(report_type(issue))
    if report_type(issue) == "executive" and issue.get("executive", {}).get("policy"):
        classes = REPORT_ELIGIBILITY["legislative"]
    if classes is None:
        return ""
    if classes == MEMBER_CLASSES:
        lines = ("All membership classes",)
    else:
        plural = {"Investor": "Investors", "Tech Company": "Tech Companies", "Ecosystem Partner": "Ecosystem Partners"}
        partner_tiers = ("Gold Partner", "Platinum Partner", "Titanium Partner")
        if all(tier in classes for tier in partner_tiers):
            first = " · ".join(plural.get(c, c) for c in classes if c not in partner_tiers)
            lines = (first, "Gold, Platinum & Titanium Partners")
        else:
            lines = (" · ".join(plural.get(c, c) for c in classes),)
    return '<div class="report-eligibility"><strong>Eligible members</strong>' + "".join(
        f'<span>{escape(line)}</span>' for line in lines if line
    ) + "</div>"


def page(title, content, *, admin=False):
    reports_current = ' aria-current="page"' if not admin and title == TITLE else ""
    admin_current = ' aria-current="page"' if admin else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | RBIA Labs</title>
<link rel="icon" type="image/png" href="/am2/assets/favicon.png?v=9.4">
<script src="/am2/theme.js?v=7.3"></script>
<link rel="stylesheet" id="labs-theme-fallback" href="/landscape-reports/labs-theme-fallback.css?v=7">
<script src="/landscape-reports/theme-fallback.js?v=7"></script>
<link rel="stylesheet" id="labs-theme-canonical" href="/shared/labs-theme.css">
<link rel="stylesheet" href="/landscape-reports/reports.css?v=10">
<link rel="alternate" type="application/rss+xml" title="{TITLE}" href="{BASE}rss.xml">
</head>
<body>
<header class="compact-header">
<a class="brand-logo rbia-wordmark" href="/" aria-label="Roanoke Blacksburg Innovation Alliance — Labs home"><img class="rbia-mark" src="/landscape-reports/rbia-mark.svg" width="108" height="113" alt=""><span class="rbia-region">Roanoke Blacksburg</span><span class="rbia-innovation">innovation</span><span class="rbia-alliance">alliance</span></a>
<div class="project-identity"><strong>RBIA Labs</strong><span>Landscape Reports</span></div>
<div class="header-links">
<nav class="report-nav" aria-label="Main navigation"><a class="report-nav-button" href="/landscape-reports/"{reports_current}>Reports</a><a class="report-nav-button" href="/landscape-reports/admin/"{admin_current}>Admin</a></nav>
<button id="theme-toggle" type="button" aria-label="Dark mode" aria-pressed="false">☾ Dark mode</button>
</div>
</header>
<main class="landscape-main">{content}</main>
<footer class="app-footer"><span>Confidential: Authorized use only</span><span><a href="{BASE}#archive">Archive</a> · <a href="{BASE}rss.xml">RSS</a> · <a href="{BASE}feed.json">JSON feed</a></span></footer>
</body>
</html>
"""


def paragraphs(value):
    return "".join(f"<p>{escape(part)}</p>" for part in value.split("\n\n") if part.strip())


def read_issues():
    issues = []
    capital_quarters = set()
    for path in sorted((ROOT / "issues").glob("*.json"), reverse=True):
        match = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:-([a-z][a-z0-9-]*))?", path.stem)
        if not match:
            raise ValueError(f"Use YYYY-MM-DD or YYYY-MM-DD-report-type for {path.name}")
        issue_date = date.fromisoformat(match.group(1))
        issue = json.loads(path.read_text())
        kind = report_type(issue)
        if match.group(2) and match.group(2) != kind:
            raise ValueError(f"Report type suffix must match issue type: {path.name}")
        if not all(issue[key].strip() for key in ("title", "summary", "lead")):
            raise ValueError(f"Incomplete issue: {path.name}")
        if kind == "employment":
            if issue["items"]:
                raise ValueError("Employment postings belong in employment.postings")
            validate_employment(issue["employment"])
        elif kind == "qcew":
            if issue["items"]:
                raise ValueError("QCEW data belong in qcew")
            validate_qcew(issue["qcew"])
        elif kind == "ip":
            if issue["items"]: raise ValueError("IP evidence belongs in ip")
            validate_ip(issue["ip"])
        elif kind == "sbir":
            if issue["items"]:
                raise ValueError("SBIR data belong in sbir")
            validate_sbir(issue["sbir"])
        elif kind == "capital":
            if issue["items"]:
                raise ValueError("Capital statistics belong in capital")
            validate_capital(issue["capital"])
            edition_quarter = issue["capital"]["latest_quarter"]
            if edition_quarter in capital_quarters:
                raise ValueError(f"Duplicate Investor Digest quarterly edition: {edition_quarter}; append supplements to the existing edition")
            capital_quarters.add(edition_quarter)
        elif kind == "events":
            if issue["items"]:
                raise ValueError("Partner events belong in events")
            validate_events(issue["events"])
        elif kind == "executive":
            if issue["items"] or not issue["executive"]["sources"]:
                raise ValueError("Executive issues require source rollups, not ordinary items")
        elif not issue["items"]:
            raise ValueError(f"Incomplete issue: {path.name}")
        for item in issue["items"]:
            required = ("id", "category", "title", "summary")
            if issue.get("report_type") == "formations":
                required += ("organization_note",)
            else:
                required += ("organization_status", "member_play")
            if not all(item[key].strip() for key in required) or not item["sources"]:
                raise ValueError(f"Incomplete item in {path.name}")
            for source in item["sources"]:
                link = urlsplit(source["url"])
                if link.scheme not in ("https", "http") or not link.hostname or not source["name"].strip():
                    raise ValueError(f"Invalid source in {path.name}")
            if kind == "legislative":
                for source in item.get("public_links", []):
                    link = urlsplit(source["url"])
                    host = (link.hostname or "").lower()
                    name = source["name"].strip()
                    if (link.scheme != "https" or not host or not name
                        or "2capconsulting" in host or "list-manage.com" in host
                        or "two capitols" in name.lower() or "two capitals" in name.lower()):
                        raise ValueError(f"Invalid public legislative link in {path.name}")
        issues.append((issue_date, path.stem, issue))
    return issues


def source_links(item):
    return " · ".join(
        f'<a href="{escape(source["url"], quote=True)}">{escape(source["name"])}</a>'
        for source in item["sources"]
    )


def opportunity_table(items, heading="Dates and opportunities", timing_key="date"):
    rows = []
    for item in items:
        rows.append(
            f'<tr><th scope="row">{escape(item.get(timing_key, "TBD"))}</th>'
            f'<td><strong>{escape(item["title"])}</strong>{paragraphs(item["summary"])}'
            f'<p class="sources">{source_links(item)}</p></td>'
            f'<td>{paragraphs(item["organization_status"])}</td>'
            f'<td>{paragraphs(item["member_play"])}</td></tr>'
        )
    return (
        f'<section class="block"><h2>{escape(heading)}</h2><div class="table-scroll" role="region" aria-label="{escape(heading, quote=True)}" tabindex="0">'
        '<table><colgroup><col class="timing"><col class="opportunity"><col class="organization"><col class="member"></colgroup><thead><tr><th scope="col">Timing</th><th scope="col">Opportunity</th>'
        '<th scope="col">What Is RBIA/RBTC Doing</th>'
        '<th scope="col">RBIA/RBTC Member Plays</th></tr></thead><tbody>'
        + "".join(rows) + '</tbody></table></div></section>'
    )


def build():
    issues = read_issues()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    for key, value in (("title", TITLE), ("link", BASE), ("description", DESCRIPTION)):
        ET.SubElement(channel, key).text = value
    entries = []
    latest = []
    executive = []
    events = []
    executive_types = {"executive", "legislative"}
    current_executive_types = set()
    current_capital = False
    current_ip = False
    current_sbir = None
    archive = []
    # Deterministic build-time fallback. The browser updates this rolling cutoff
    # against today's date without requiring a fresh deployment.
    cutoff = issues[0][0] - timedelta(days=30) if issues else None
    for day, slug, issue in issues:
        iso_day = day.isoformat()
        url = BASE + slug + "/"
        is_nofo = issue.get("report_type") == "nofo" or issue["title"].startswith("Virginia NOFO Briefing")
        display_title = issue["title"].split(" | ", 1)[0] if is_nofo else issue["title"]
        date_class = ' class="issue-date"'
        eligibility = eligibility_label(issue)
        kind = report_type(issue)
        if kind not in REPORT_ELIGIBILITY:
            kind = "other"
        if kind in executive_types:
            destination_list = archive if kind in current_executive_types else executive
            current_executive_types.add(kind)
        elif kind == "events":
            destination_list = archive if events else events
        elif kind == "ip":
            destination_list = archive if current_ip else latest
            current_ip = True
        elif kind == "sbir":
            destination_list = archive if current_sbir else latest
            current_sbir = current_sbir or slug
        elif kind == "capital":
            destination_list = archive if current_capital else latest
            current_capital = True
        else:
            destination_list = archive if cutoff and day < cutoff else latest
        card_summary = "RBTC actively advocates for a Region 2 business environment that is favorable to the technology industries we are in service to.  This report is curated for ecosystem organizers regarding policy discussions that are relevant for their strategic planning." if kind == "legislative" else issue["summary"]
        card_hidden = " hidden" if destination_list is archive else ""
        destination_list.append(f'<li class="block"{card_hidden} data-type="{escape(kind, quote=True)}" data-date="{iso_day}"><div class="report-heading"><div><time datetime="{iso_day}">{day:%B %d, %Y}</time>'
                                f'<h3><a href="{url}">{escape(display_title)}</a></h3></div>{eligibility}</div>'
                                f'<p>{escape(card_summary)}</p></li>')
        article = [f'<article><div class="report-heading"><div><time{date_class} datetime="{iso_day}">{day:%B %d, %Y}</time>',
                   f'<h1>{escape(display_title)}</h1></div>{eligibility}</div>']
        if issue.get("best_move"):
            article.append(f'<p class="best-move"><strong>Best move this week</strong><br>{escape(issue["best_move"])}</p>')
        if kind == "legislative":
            article.append(f'<h2>{escape(issue["headline"])}</h2>')
            article.append(f'<p class="sources">Compiled {escape(issue["compiled_on"])} from the original dated source. Historical snapshot; not a current policy update.</p>')
        article.append(paragraphs(issue["lead"]))
        if issue.get("report_type") == "formations":
            article.append(render_formations(issue["formations"]))
        if kind == "employment":
            article.append(render_employment(issue["employment"]))
        if kind == "qcew":
            article.append(render_qcew(issue["qcew"]))
        if kind == "ip":
            article.append(render_ip(issue["ip"]))
        if kind == "sbir":
            article.append(render_sbir(issue["sbir"]))
        if kind == "capital":
            article.append(render_capital(issue["capital"]))
        if kind == "executive":
            article.append(render_executive(issue["executive"]))
        if kind == "events":
            article.append(render_events(issue["events"], day, issue.get("event_coverage")))
        watchlist = [item for item in issue["items"] if is_nofo and item["category"].casefold() == "funding watchlist"]
        opportunities = [item for item in issue["items"] if item.get("date") and item not in watchlist]
        if opportunities:
            heading = "Funding Tracker: Current Opportunities" if is_nofo else "Dates and opportunities"
            article.append(opportunity_table(opportunities, heading))
        if watchlist:
            article.append(opportunity_table(watchlist, "Funding Watchlist: Opportunities We're Tracking", "timing"))
        sections = {}
        for item in issue["items"]:
            if item.get("date") or item in watchlist:
                continue
            sections.setdefault(item["category"], []).append(item)
        for category, items in sections.items():
            article.append(f'<section class="block"><h2>{escape(category)}</h2>')
            for item in items:
                article.append(f'<div class="development"><h3>{escape(item["title"])}</h3>{paragraphs(item["summary"])}')
                if issue.get("report_type") == "formations":
                    article.append(paragraphs(item["organization_note"]))
                elif kind == "legislative":
                    article.append('<h4>Status as of this edition</h4>' + paragraphs(item["organization_status"])
                        + '<h4>Regional implications</h4>' + paragraphs(item["member_play"]))
                else:
                    article.append(
                        '<h4>What Is RBIA/RBTC Doing</h4>' + paragraphs(item["organization_status"])
                        + '<h4>RBIA/RBTC Member Plays</h4>' + paragraphs(item["member_play"])
                    )
                if kind == "legislative" and item.get("public_links"):
                    article.append('<p class="sources">' + source_links({"sources": item["public_links"]}) + "</p>")
                elif kind != "legislative":
                    article.append('<p class="sources">' + source_links(item) + "</p>")
                article.append("</div>")
            article.append("</section>")
        if kind == "legislative":
            if issue.get("changes"):
                article.append('<section class="block"><h2>Changes since the previous captured edition</h2>' + paragraphs(issue["changes"]) + '</section>')
            if issue["dates"]:
                article.append('<section class="block"><h2>Key dates</h2><ul>')
                for event in issue["dates"]:
                    article.append(f'<li><strong>{escape(event["date"])}</strong> — {escape(event["event"])}</li>')
                article.append('</ul></section>')
        article.append("</article>")
        destination = OUTPUT / slug
        destination.mkdir(exist_ok=True)
        (destination / "index.html").write_text(page(display_title, "".join(article)), encoding="utf-8")
        # Never put restricted analysis into the general-purpose feeds.
        if kind in {"legislative", "events", "capital", "sbir", "ip"}:
            continue
        entry = ET.SubElement(channel, "item")
        timestamp = (day - date(1970, 1, 1)).days * 86400
        for key, value in (("title", issue["title"]), ("description", issue["summary"]),
                           ("link", url), ("guid", url), ("pubDate", formatdate(timestamp, usegmt=True))):
            ET.SubElement(entry, key).text = value
        entries.append({"id": url, "url": url, "title": issue["title"],
                        "summary": issue["summary"], "content_text": "\n\n".join(filter(None, [issue.get("best_move"), issue["lead"]])),
                        "date_published": f"{iso_day}T00:00:00Z",
                        "_landscape": {"developments": issue["items"], **({"employment": issue["employment"]} if kind == "employment" else {}), **({"qcew": issue["qcew"]} if kind == "qcew" else {}), **({"executive": issue["executive"]} if kind == "executive" and not issue["executive"].get("schema_version") == 2 else {})}})
    for folder in OUTPUT.iterdir():
        if folder.is_dir() and folder.name not in {slug for _, slug, _ in issues} | {"admin", "sbir"}:
            raise ValueError(f"Remove the obsolete generated issue directory: {folder}")
    intro = escape(DESCRIPTION).replace("navigator@rbtc.tech", '<a href="mailto:navigator@rbtc.tech">navigator@rbtc.tech</a>')
    latest_empty = " hidden" if latest else ""
    archive_empty = " hidden" if archive else ""
    archive_count = f"{len(archive)} archived briefing{'s' if len(archive) != 1 else ''} available. Enter a search or select a filter to view results." if archive else ""
    executive_empty = " hidden" if executive else ""
    events_empty = " hidden" if events else ""
    tracker_card = ('<li class="block" data-type="sbir-tracker" data-date="'+current_sbir[:10]+'"><h3><a href="/landscape-reports/sbir/">SBIR | STTR Tracker</a></h3><p>Quarterly commercialization activity and a searchable rolling 24-month award inventory.</p></li>' if current_sbir else '')
    listing = (
        '<section aria-labelledby="executive-heading" class="executive-section"><h2 id="executive-heading">Latest Executive Briefings</h2>'
        f'<ol id="executive-reports" class="archive">{"".join(executive)}</ol>'
        f'<p id="executive-empty" class="archive-message"{executive_empty}>No executive briefings published yet.</p></section>'
        '<section aria-labelledby="events-heading" class="executive-section"><h2 id="events-heading">Event Tracking</h2>'
        f'<ol id="event-reports" class="archive">{"".join(events)}</ol>'
        f'<p id="events-empty" class="archive-message"{events_empty}>No event tracking reports published yet.</p></section>'
        '<section aria-labelledby="latest-heading"><h2 id="latest-heading">Latest Briefings</h2>'
        f'<ol id="latest-reports" class="archive">{tracker_card}{"".join(latest)}</ol>'
        f'<p id="latest-empty" class="archive-message"{latest_empty}>No current briefings.</p></section>'
        '<section id="archive" class="archive-section" aria-labelledby="archive-heading">'
        '<h2 id="archive-heading">Archive</h2><p class="archive-intro">Search previous executive, event tracking and Investor Digest editions, and other briefings older than 30 days.</p>'
        '<div class="archive-filters" role="group" aria-label="Search archived briefings">'
        '<label for="archive-query" class="archive-query">Search<input type="search" id="archive-query" placeholder="Search titles, summaries or dates"></label>'
        '<label for="archive-from">From<input type="date" id="archive-from"></label>'
        '<label for="archive-through">Through<input type="date" id="archive-through"></label>'
        '<label for="archive-type">Report type<select id="archive-type">'
        '<option value="">All report types</option><option value="nofo">NOFO Briefing</option>'
        '<option value="startup">Startup Briefing</option><option value="formations">Business Formation Briefing</option><option value="capital">Investor Digest</option><option value="sbir">SBIR/STTR Digest</option><option value="ip">Translation and Commercialization Activity Digest</option>'
        '<option value="legislative">Legislative Intelligence</option><option value="executive">Executive Briefing</option><option value="employment">Aggregated Regional Employment Opportunities</option><option value="qcew">Region 2 Employment Growth Briefing</option><option value="events">Regional Ecosystem Events</option><option value="other">Other reports</option></select></label>'
        '<button type="button" id="archive-clear">Clear filters</button></div>'
        f'<p id="archive-status" class="archive-message" role="status">{archive_count}</p>'
        f'<p id="archive-empty" class="archive-message"{archive_empty}>No archived briefings yet.</p>'
        f'<ol id="archived-reports" class="archive" hidden>{"".join(archive)}</ol>'
        '<noscript><p class="archive-message">Enable JavaScript to search archived briefings.</p></noscript>'
        '</section><script src="/landscape-reports/archive-filter.js?v=9" defer></script>'
    )
    (OUTPUT / "index.html").write_text(page(TITLE, f'<h1>{TITLE}</h1><p class="intro">{intro}</p>{listing}'), encoding="utf-8")
    if current_sbir:
        tracker = OUTPUT / "sbir"
        tracker.mkdir(exist_ok=True)
        state = json.loads((ROOT / "sbir/latest.json").read_text())
        (tracker / "index.html").write_text(page("SBIR | STTR Tracker", render_tracker(state, current_sbir)), encoding="utf-8")
    admin = OUTPUT / "admin"
    admin.mkdir(exist_ok=True)
    (admin / "index.html").write_text(page("Landscape Reports Admin", render_admin(issues, report_type), admin=True).replace("</head>", '<meta name="robots" content="noindex, nofollow">\n</head>'), encoding="utf-8")
    ET.ElementTree(rss).write(OUTPUT / "rss.xml", encoding="utf-8", xml_declaration=True)
    feed = {"version": "https://jsonfeed.org/version/1.1", "title": TITLE,
            "home_page_url": BASE, "feed_url": BASE + "feed.json", "items": entries}
    (OUTPUT / "feed.json").write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
