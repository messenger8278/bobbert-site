"""Render the operations snapshot from approved issues, never private intake logs."""
from html import escape
from pathlib import Path
import csv
import json

ROOT = Path(__file__).resolve().parent
REPORTS = [
    ("nofo", "NOFO Briefing", "Weekly", 7),
    ("startup", "Startup Briefing", "Weekly", 7),
    ("formations", "Business Formation Briefing", "Weekly", 7),
    ("employment", "Jobs Report | Region 2", "Weekly", 7),
    ("qcew", "Employment Growth | QCEW", "Weekly check", 7),
    ("events", "Regional Ecosystem Events", "Weekly", 7),
    ("legislative", "Legislative Intelligence", "Email-driven / monthly review", 0),
    ("executive", "Executive Briefing", "Weekly month-to-date rollup", 7),
]
STATUS = {
    "partial": ("Partial coverage", "warning"), "imported": ("Imported", "good"),
    "collected": ("Collected", "good"), "feed_required": ("Feed required", "warning"),
    "permission_required": ("Permission required", "warning"),
    "directory": ("Referral only", "neutral"), "needs_review": ("Needs review", "warning"),
    "failed": ("Failed", "bad"), "error": ("Failed", "bad"),
    "not_collected": ("Not collected", "warning"), "not_run": ("Not collected", "warning"), "unknown": ("Not instrumented", "neutral"),
    "cited": ("Cited in edition", "neutral"), "snapshot": ("Snapshot recorded", "good"),
    "manual": ("External input", "neutral"), "rollup": ("Included in rollup", "neutral"),
    "disabled": ("Disabled", "neutral"), "updated": ("Updated", "good"),
    "unchanged": ("Checked / unchanged", "good"),
    "unverified": ("Unverified", "warning"), "baseline": ("Baseline only", "warning"),
}
def source(name, url="", status="unknown", method="", checked="", count=None, note=""):
    return dict(name=name, url=url, status=status, method=method, checked=checked, count=count, note=note)

def sources_for(kind, issue):
    if kind == "employment":
        data = issue["employment"]
        registry = {r["id"]: r for r in json.loads((ROOT / "jobs/sources.json").read_text())}
        modes = {"detail":"Detail scraper","downtown":"Inline scraper","feed":"Provider feed needed",
                 "restricted":"Authorized export needed","directory":"Referral directory"}
        result = []
        for item in data["coverage"]:
            r = registry.get(item["id"], {})
            result.append(source(item["name"], item["url"], item["status"],
                modes.get(r.get("mode"), r.get("mode", "Unknown")), data.get("collected_at", ""),
                item.get("count"), {
                    "partial":"Validate completeness and work locations.",
                    "feed_required":"Request an approved provider feed.",
                    "permission_required":"Obtain an authorized export.",
                    "directory":"Referral links; not an independent feed.",
                    "needs_review":"Review adapter and source coverage.",
                    "error":"Investigate the collector error in the private run log.",
                    "not_run":"No collection was attempted in this snapshot.",
                }.get(item["status"], "")))
        return result
    if kind == "events":
        n = issue.get("event_coverage", {}).get("novi", {})
        return [source("Novi public calendar","https://signage.bobbert.com/api/rbtc-events",
                       n.get("status","not_collected"),"Read-only feed",n.get("checked_at",""),n.get("count"),
                       "Feed is limited to six upcoming listings within 60 days."),
                source("Slack partner events",status="manual",method="Reviewed inventory",
                       note="No independent collection timestamp is recorded.")]
    if kind == "qcew":
        q = issue["qcew"]
        return [source(s["name"],s["url"],"snapshot" if q.get("monthly_checked") else "unknown",
                       "Official CSV",q.get("monthly_checked","")) for s in q.get("monthly_sources", [])] + [
               source(s["name"],s["url"],"cited","Reference") for s in q.get("sources",[])]
    if kind == "formations":
        d = issue["formations"]
        return [source("Membership Mapper","https://membership.bobbert.com/?layer=formations","snapshot",
                       "Reviewed Mapper export",d.get("snapshot",""),len(d.get("records",[]))),
                source("Virginia SCC","https://cis.scc.virginia.gov/","cited","Upstream registry",
                       note="Direct collection health is not recorded here.")]
    if kind == "legislative":
        return [source("Legislative correspondence",status="manual",method="Reviewed email",
                       note="No automated inbox telemetry is recorded.")]
    if kind == "executive":
        return [source(s["title"],"/landscape-reports/"+s["slug"]+"/","rollup","Published report",
                       s["date"]) for s in issue["executive"]["sources"]]
    seen = set()
    rows = []
    for item in issue["items"]:
        for s in item["sources"]:
            if s["url"] not in seen:
                seen.add(s["url"])
                rows.append(source(s["name"],s["url"],"cited","Published citation",
                                   note="Citation does not establish collector health."))
    if kind == "startup":
        with (ROOT / "sources.csv").open() as f:
            for s in csv.DictReader(f):
                if s["url"] not in seen:
                    rows.append(source(s["name"],s["url"],"unknown","Warm-source registry"))
    return rows

def badge(status):
    label, tone = STATUS.get(status, (status.replace("_"," ").capitalize(),"neutral"))
    return f'<span class="admin-badge {tone}">{escape(label)}</span>'

def report_status(kind, issue, rows):
    if kind == "employment":
        statuses = {r["status"] for r in rows}
        if statuses.intersection({"partial","feed_required","permission_required","needs_review","failed","error","not_collected","not_run"}):
            return "partial"
        return "collected" if rows and statuses <= {"collected","imported"} else "unknown"
    if kind == "events":
        return issue.get("event_coverage",{}).get("novi",{}).get("status","not_collected")
    if kind == "qcew":
        return issue["qcew"].get("status","unknown")
    if kind == "formations":
        return "snapshot"
    if kind == "legislative":
        return "manual"
    if kind == "executive":
        return "rollup"
    return "unknown"

def render_admin(issues, report_type):
    cards = []
    totals = {"good":0,"warning":0,"neutral":0,"bad":0}
    for kind, title, cadence, interval in REPORTS:
        editions = [(day,slug,i) for day,slug,i in issues if report_type(i)==kind]
        if not editions:
            continue
        day,slug,issue = editions[0]
        rows = sources_for(kind,issue)
        status = report_status(kind,issue,rows)
        tone = STATUS.get(status, ("","neutral"))[1]
        totals[tone] += 1
        rows.sort(key=lambda r: ({"bad":0,"warning":1,"neutral":2,"good":3}[STATUS.get(r["status"],("","neutral"))[1]],r["name"].casefold()))
        cells = []
        for r in rows:
            name = escape(r["name"])
            if r["url"]:
                name = f'<a href="{escape(r["url"], quote=True)}">{name}</a>'
            checked = escape(r["checked"] or "Not recorded")
            count = "—" if r["count"] is None else str(r["count"])
            cells.append(f'<tr><th scope="row">{name}<small>{escape(r["method"])}</small></th>'
                         f'<td>{badge(r["status"])}</td><td>{checked}</td><td>{count}</td><td>{escape(r["note"] or "—")}</td></tr>')
        history = "".join(f'<li><a href="/landscape-reports/{s}/">{d.isoformat()}</a></li>' for d,s,_ in editions[:12])
        cards.append(f'<details class="admin-report" data-date="{day.isoformat()}" data-interval="{interval}" data-tone="{tone}">'
                     f'<summary><span class="admin-chevron" aria-hidden="true"></span><span class="admin-title"><strong>{escape(title)}</strong>'
                     f'<small>{escape(cadence)} · {len(rows)} sources · Edition {day.isoformat()}</small></span>'
                     f'<span class="admin-freshness"></span>{badge(status)}</summary>'
                     f'<div class="admin-body"><div class="admin-toolbar"><h2>Source inventory</h2>'
                     f'<a href="/landscape-reports/{slug}/">Open latest report</a></div>'
                     '<div class="table-scroll" tabindex="0"><table><thead><tr><th>Source / method</th><th>Recorded status</th>'
                     '<th>Snapshot / check</th><th>Records</th><th>Follow-up</th></tr></thead><tbody>'
                     + "".join(cells) + '</tbody></table></div>'
                     '<h3>Edition history</h3><ul class="admin-history">'+history+'</ul></div></details>')
    return ('<link rel="stylesheet" href="/landscape-reports/admin.css?v=1">'
            '<div class="admin-heading"><h1>Landscape Reports Admin</h1><a href="/landscape-reports/">All reports</a></div>'
            '<p class="intro">Source coverage and publication status from the latest approved report data.</p>'
            '<div class="admin-metrics">'
            f'<div><small>Monitored reports</small><strong>{len(cards)}</strong></div>'
            f'<div><small>Recorded updates</small><strong>{totals["good"]}</strong></div>'
            f'<div><small>Coverage needs attention</small><strong>{totals["warning"]+totals["bad"]}</strong></div>'
            f'<div><small>Other / not instrumented</small><strong>{totals["neutral"]}</strong></div></div>'
            '<p class="admin-notice">Read-only publication snapshot. Dates shown are recorded source or edition dates, not live job-run timestamps. '
            'Scheduler health, retry controls and private execution logs are not connected.</p>'
            '<div class="admin-toolbar"><h2>Report monitor</h2><div><button type="button" id="admin-expand">Expand all</button> '
            '<button type="button" id="admin-collapse">Collapse all</button></div></div>'
            + "".join(cards) + '<script src="/landscape-reports/admin.js?v=1" defer></script>')
