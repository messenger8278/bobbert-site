"""Render reviewed issues into the existing Cloudflare static asset directory."""
from datetime import date
from email.utils import formatdate
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT.parent / "public" / "landscape-reports"
BASE = "https://labs.bobbert.com/landscape-reports/"
TITLE = "Landscape Reports"
DESCRIPTION = "A weekly look at capital, talent, innovation, and opportunity across GO Virginia Region 2."


def page(title, content):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | RBIA Labs</title>
<link rel="stylesheet" href="/landscape-reports/reports.css">
<link rel="alternate" type="application/rss+xml" title="{TITLE}" href="{BASE}rss.xml">
</head>
<body>
<header><nav aria-label="Main"><a href="/">RBIA / RBTC Labs</a>
<a href="{BASE}">Landscape Reports</a></nav></header>
<main>{content}</main>
<footer><a href="{BASE}rss.xml">RSS</a> · <a href="{BASE}feed.json">JSON feed</a></footer>
</body>
</html>
"""


def paragraphs(value):
    return "".join(f"<p>{escape(part)}</p>" for part in value.split("\n\n") if part.strip())


def read_issues():
    issues = []
    for path in sorted((ROOT / "issues").glob("*.json"), reverse=True):
        issue_date = date.fromisoformat(path.stem)
        if issue_date.isoformat() != path.stem:
            raise ValueError(f"Use YYYY-MM-DD for {path.name}")
        issue = json.loads(path.read_text())
        if not all(issue[key].strip() for key in ("title", "summary", "lead")) or not issue["items"]:
            raise ValueError(f"Incomplete issue: {path.name}")
        for item in issue["items"]:
            if not all(item[key].strip() for key in ("id", "category", "title", "summary", "organization_status", "member_play")) or not item["sources"]:
                raise ValueError(f"Incomplete item in {path.name}")
            for source in item["sources"]:
                link = urlsplit(source["url"])
                if link.scheme not in ("https", "http") or not link.hostname or not source["name"].strip():
                    raise ValueError(f"Invalid source in {path.name}")
        issues.append((issue_date, issue))
    return issues


def source_links(item):
    return " · ".join(
        f'<a href="{escape(source["url"], quote=True)}">{escape(source["name"])}</a>'
        for source in item["sources"]
    )


def opportunity_table(items):
    rows = []
    for item in items:
        rows.append(
            f'<tr><th scope="row">{escape(item["date"])}</th>'
            f'<td><strong>{escape(item["title"])}</strong>{paragraphs(item["summary"])}'
            f'<p class="sources">{source_links(item)}</p></td>'
            f'<td>{paragraphs(item["organization_status"])}</td>'
            f'<td>{paragraphs(item["member_play"])}</td></tr>'
        )
    return (
        '<section><h2>Dates and opportunities</h2><div class="table-scroll">'
        '<table><thead><tr><th scope="col">Timing</th><th scope="col">Opportunity</th>'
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
    archive = []
    for day, issue in issues:
        slug = day.isoformat()
        url = BASE + slug + "/"
        archive.append(f'<li><time datetime="{slug}">{day:%B %d, %Y}</time>'
                       f'<h3><a href="{url}">{escape(issue["title"])}</a></h3>'
                       f'<p>{escape(issue["summary"])}</p></li>')
        article = [f'<article><time datetime="{slug}">{day:%B %d, %Y}</time>',
                   f'<h1>{escape(issue["title"])}</h1>']
        if issue.get("best_move"):
            article.append(f'<p class="best-move"><strong>Best move this week</strong><br>{escape(issue["best_move"])}</p>')
        article.append(paragraphs(issue["lead"]))
        opportunities = [item for item in issue["items"] if item.get("date")]
        if opportunities:
            article.append(opportunity_table(opportunities))
        sections = {}
        for item in issue["items"]:
            if item.get("date"):
                continue
            sections.setdefault(item["category"], []).append(item)
        for category, items in sections.items():
            article.append(f'<section><h2>{escape(category)}</h2>')
            for item in items:
                article.append(f'<h3>{escape(item["title"])}</h3>{paragraphs(item["summary"])}')
                article.append(
                    '<h4>What Is RBIA/RBTC Doing</h4>' + paragraphs(item["organization_status"])
                    + '<h4>RBIA/RBTC Member Plays</h4>' + paragraphs(item["member_play"])
                )
                article.append('<p class="sources">' + source_links(item) + "</p>")
            article.append("</section>")
        article.append("</article>")
        destination = OUTPUT / slug
        destination.mkdir(exist_ok=True)
        (destination / "index.html").write_text(page(issue["title"], "".join(article)), encoding="utf-8")
        entry = ET.SubElement(channel, "item")
        timestamp = (day - date(1970, 1, 1)).days * 86400
        for key, value in (("title", issue["title"]), ("description", issue["summary"]),
                           ("link", url), ("guid", url), ("pubDate", formatdate(timestamp, usegmt=True))):
            ET.SubElement(entry, key).text = value
        entries.append({"id": url, "url": url, "title": issue["title"],
                        "summary": issue["summary"], "content_text": "\n\n".join(filter(None, [issue.get("best_move"), issue["lead"]])),
                        "date_published": f"{slug}T00:00:00Z",
                        "_landscape": {"developments": issue["items"]}})
    for folder in OUTPUT.iterdir():
        if folder.is_dir() and folder.name not in {day.isoformat() for day, _ in issues}:
            raise ValueError(f"Remove the obsolete generated issue directory: {folder}")
    listing = '<ol class="archive">' + "".join(archive) + '</ol>' if archive else '<p>No issues have been published yet.</p>'
    (OUTPUT / "index.html").write_text(page(TITLE, f'<h1>{TITLE}</h1><p class="intro">{DESCRIPTION}</p><h2>Issue archive</h2>{listing}'), encoding="utf-8")
    ET.ElementTree(rss).write(OUTPUT / "rss.xml", encoding="utf-8", xml_declaration=True)
    feed = {"version": "https://jsonfeed.org/version/1.1", "title": TITLE,
            "home_page_url": BASE, "feed_url": BASE + "feed.json", "items": entries}
    (OUTPUT / "feed.json").write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
