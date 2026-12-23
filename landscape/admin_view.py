"""Render the operations snapshot from approved issues, never private intake logs."""
from html import escape
from pathlib import Path
import csv
import json
from source_monitor import render_source_monitor
from capital.labels import display_quarters

ROOT = Path(__file__).resolve().parent
# Each report owns its own SLA. Weekly buffers are exceeded after 8/16 days;
# monthly thresholds start at 32/64 days. Zero denotes an exempt report.
REPORTS = [
    ("nofo", "NOFO Briefing", "Weekly", 8, 16, False),
    ("startup", "Startup Briefing", "Weekly", 8, 16, False),
    ("formations", "Business Formation Briefing", "Monthly", 32, 64, True),
    ("capital", "Investor Digest", "Quarterly", 96, 192, True),
    ("employment", "Jobs Report | Region 2", "Weekly", 8, 16, False),
    ("qcew", "Employment Growth | QCEW", "Monthly", 32, 64, True),
    ("events", "Regional Ecosystem Events", "Weekly", 8, 16, False),
    ("legislative", "Legislative Intelligence", "As needed", 0, 0, False),
    ("executive", "Executive Briefing", "Weekly rollup", 8, 16, False),
]
POLICIES = {r[0]: r for r in REPORTS}
LEGISLATIVE_NOTE = ("Publication frequency follows the legislative calendar and the emergence "
                    "of policy developments relevant to our regional ecosystem.")
STATUS = {
    "partial": ("Partial coverage", "warning"), "imported": ("Imported", "good"),
    "collected": ("Collected", "good"), "feed_required": ("Feed required", "warning"),
    "permission_required": ("Permission required", "warning"),
    "directory": ("Referral only", "neutral"), "needs_review": ("Needs review", "warning"),
    "failed": ("Failed", "bad"), "error": ("Failed", "bad"),
    "not_collected": ("Not collected", "warning"), "not_run": ("Not collected", "warning"), "unknown": ("Unverified", "neutral"),
    "cited": ("Cited in edition", "neutral"), "snapshot": ("Snapshot recorded", "good"),
    "manual": ("External input", "neutral"), "rollup": ("Included in rollup", "neutral"),
    "disabled": ("Disabled", "neutral"), "healthy": ("Healthy", "good"),
    "as_needed": ("As needed", "neutral"), "rollup_summary": ("Rollup", "good"), "dependency_warning": ("Dependency warning", "warning"), "updated": ("Healthy", "good"),
    "unchanged": ("Checked / unchanged", "good"),
    "unverified": ("Unverified", "neutral"), "baseline": ("Baseline only", "warning"),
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
                       ("healthy" if n.get("status") in {"partial","collected"} else n.get("status","not_collected")),"Read-only feed",n.get("checked_at",""),n.get("count"),
                       "Intended scope: six-week outlook; upstream feed capped at six listings within 60 days."),
                source("Slack partner events",status="manual",method="Reviewed inventory",
                       note="No independent collection timestamp is recorded.")]
    if kind == "capital":
        d = issue["capital"]
        return [
            source("SEC Form D quarterly archives",d["sources"][0]["url"],"collected","Quarterly ZIP / TSV",d["sec_checked"],d["va"]["filings"],
                   f"Archive coverage: {display_quarters(d['period'])}; incremental EDGAR feed not yet implemented."),
            source("U.S. Census Geocoder",d["sources"][2]["url"],"partial" if d["unmatched"] else "collected","Batch geocoding API",d["census_checked"],d["matched"],
                   f"{d['unmatched']:,} statewide filings unmatched; results use current geography and exact matches only."),
        ]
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
        return "healthy" if issue.get("event_coverage",{}).get("novi",{}).get("status") in {"partial","collected"} else issue.get("event_coverage",{}).get("novi",{}).get("status","not_collected")
    if kind == "qcew":
        return issue["qcew"].get("status","unknown")
    if kind == "formations":
        return "healthy"
    if kind == "legislative":
        return "as_needed"
    if kind == "executive":
        return "rollup"
    # Research-driven reports can publish an explicit reviewed assessment.
    assessment = issue.get("source_health")
    return assessment if isinstance(assessment, str) and assessment in {"healthy", "partial", "failed", "unverified"} else "unverified"

def health_status(kind, issue, rows):
    """Report-level status, distinct from an individual source's label."""
    value = report_status(kind, issue, rows)
    if value in {"collected", "imported", "updated", "unchanged", "snapshot", "healthy"}:
        return "healthy"
    if value in {"unknown", "cited", "rollup", "unverified", "manual"}:
        return "unverified"
    return value

def freshness_attrs(kind, day):
    _, _, _, stale, rotten, inclusive = POLICIES[kind]
    return (f'data-date="{escape(str(day), quote=True)}" data-stale="{stale}" '
            f'data-rotten="{rotten}" data-inclusive="{int(inclusive)}"')

def executive_dependencies(issue, by_slug, report_type):
    """Evaluate newest edition actually incorporated per report family."""
    selected = {}
    for entry in issue["executive"]["sources"]:
        match = by_slug.get(entry["slug"])
        kind = entry.get("kind") or (report_type(match[2]) if match else None)
        if kind not in POLICIES or kind == "executive":
            continue
        if kind not in selected or entry["date"] > selected[kind]["date"]:
            selected[kind] = entry
    deps = []
    for kind, title, *_ in REPORTS:
        if kind == "executive":
            continue
        entry = selected.get(kind)
        if not entry and kind in {"legislative", "capital"}:  # As-needed or not yet included in the rollup schema.
            continue
        if not entry:
            deps.append((kind, title, None, "", "not_collected"))
            continue
        match = by_slug.get(entry["slug"])
        status = health_status(kind, match[2], sources_for(kind, match[2])) if match else "unverified"
        deps.append((kind, title, entry["date"], entry["slug"], status))
    return deps

def dependency_status(deps):
    statuses = [d[4] for d in deps if d[0] != "legislative"]
    if any(STATUS.get(s, ("","neutral"))[1] in {"warning","bad"} for s in statuses):
        return "dependency_warning"
    if any(s != "healthy" for s in statuses):
        return "unverified"
    return "healthy" if statuses else "unverified"

def render_dependencies(deps):
    rows = []
    for kind, title, day, slug, status in deps:
        name = escape(title)
        if slug:
            name = f'<a href="/landscape-reports/{escape(slug, quote=True)}/">{name}</a>'
        rows.append(f'<tr class="admin-dependency" {freshness_attrs(kind, day or "")} data-health="{status}">'
                    f'<th scope="row">{name}</th><td>{escape(day or "Not included")}</td>'
                    f'<td><span class="admin-freshness admin-badge neutral">{"As needed" if kind == "legislative" else "Not included" if not day else "—"}</span></td>'
                    f'<td>{badge(status)}</td></tr>')
    return ('<h3>Rollup dependencies</h3><p class="admin-dependency-note">Latest edition actually included from each report family; '
            'historical editions remain in the source inventory.</p><div class="table-scroll" tabindex="0">'
            '<table><thead><tr><th>Underlying report</th><th>Included edition</th><th>Freshness</th><th>Source health</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody></table></div>')

def render_admin(issues, report_type):
    cards = []
    totals = {"good":0,"warning":0,"neutral":0,"bad":0}
    by_slug = {slug: (day,slug,issue) for day,slug,issue in issues}
    for kind, title, cadence, stale, rotten, inclusive in REPORTS:
        editions = [(day,slug,i) for day,slug,i in issues if report_type(i)==kind]
        if not editions:
            continue
        day,slug,issue = editions[0]
        rows = sources_for(kind,issue)
        deps = executive_dependencies(issue, by_slug, report_type) if kind == "executive" else []
        status = "rollup_summary" if kind == "executive" else health_status(kind,issue,rows)
        tone = STATUS.get(status, ("","neutral"))[1]
        if status != "rollup_summary":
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
        freshness = "As needed" if not stale else "—"
        note = (f'<p class="admin-notice">{LEGISLATIVE_NOTE}</p>' if kind == "legislative" else
                '<p class="admin-notice">Weekly digest supplement: pending EDGAR integration. No weekly collection or publication date is recorded yet. Quarterly edition freshness is measured independently; planned weekly supplement thresholds are greater than 8 and 16 days.</p>' if kind == "capital" else "")
        refresh = (issue.get("employment",{}).get("collected_at") if kind == "employment" else
                   issue.get("event_coverage",{}).get("novi",{}).get("checked_at") if kind == "events" else
                   issue.get("qcew",{}).get("monthly_checked") if kind == "qcew" else
                   issue.get("formations",{}).get("snapshot") if kind == "formations" else
                   issue.get("capital",{}).get("sec_checked") if kind == "capital" else None)
        refresh_note = f'<small>Last recorded data refresh: {escape(refresh)}</small>' if refresh else ""
        cards.append(f'<details id="admin-report-{kind}" class="admin-report" {freshness_attrs(kind, day.isoformat())} data-kind="{kind}" data-health="{status}" data-tone="{tone}">'
                     f'<summary><span class="admin-chevron" aria-hidden="true"></span><span class="admin-title"><strong>{escape(title)}</strong>'
                     f'<small>{escape(cadence)} · {len(rows)} sources · <a class="admin-edition" href="/landscape-reports/{slug}/">Last Published Edition</a> · {day:%B %d, %Y}</small>{refresh_note}</span>'
                     f'<span class="admin-indicator"><small>Freshness</small><span class="admin-freshness admin-badge neutral">{freshness}</span><small class="admin-age"></small></span>'
                     f'<span class="admin-indicator"><small>Source health</small><span class="admin-health">{badge(status)}</span></span></summary>'
                     f'<div class="admin-body">{note}<div class="admin-toolbar"><h2>Source inventory</h2></div>'
                     + (render_dependencies(deps) if deps else "") +
                     '<div class="table-scroll" tabindex="0"><table><thead><tr><th>Source / method</th><th>Recorded status</th>'
                     '<th>Snapshot / check</th><th>Records</th><th>Follow-up</th></tr></thead><tbody>'
                     + "".join(cells) + '</tbody></table></div>'
                     '<h3>Edition history</h3><ul class="admin-history">'+history+'</ul></div></details>')
    return ('<link rel="stylesheet" href="/landscape-reports/admin.css?v=3">'
            '<div class="admin-heading"><h1>Landscape Reports Admin</h1></div>'
            '<p class="intro">Source coverage and publication status from the latest approved report data.</p>'
            '<div class="admin-metrics">'
            f'<div><small>Monitored reports</small><strong>{len(cards)}</strong></div>'
            '<div><small>Freshness warnings</small><strong id="admin-freshness-count">—</strong></div>'
            f'<div><small>Healthy reports</small><strong id="admin-healthy-count">{totals["good"]}</strong></div>'
            f'<div><small>Source health warnings</small><strong id="admin-source-count">{totals["warning"]+totals["bad"]}</strong></div></div>'
            '<p class="admin-notice">Freshness uses each report’s publication cadence; source health reflects expected coverage. Legislative Intelligence is assessed as needed. Unverified means completeness has not been established. '
            'Source refresh dates are shown when recorded; no live job-run telemetry is implied.</p>'
            '<div class="admin-toolbar"><h2>Report monitor</h2><div><button type="button" id="admin-expand">Expand all</button> '
            '<button type="button" id="admin-collapse">Collapse all</button></div></div>'
            + "".join(cards) + render_source_monitor(issues, report_type, sources_for, REPORTS, STATUS, badge) + '<script src="/landscape-reports/admin.js?v=4" defer></script>')
