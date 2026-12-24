"""Render the operations snapshot from approved issues, never private intake logs."""
from html import escape
from pathlib import Path
import csv
import json
from source_monitor import render_source_monitor
from automation_view import render_automation_monitor
from capital.labels import display_quarters

ROOT = Path(__file__).resolve().parent
# Each report owns its own SLA. Weekly buffers are exceeded after 8/16 days;
# monthly thresholds start at 32/64 days. Zero denotes an exempt report.
REPORTS = [
    ("nofo", "NOFO Briefing", "Weekly", 8, 16, False),
    ("startup", "Startup Briefing", "Weekly", 8, 16, False),
    ("formations", "Business Formation Briefing", "Monthly", 32, 64, True),
    ("ip", "Translation and Commercialization Activity Digest", "Quarterly digest · weekly updates", 8, 16, False),
    ("sbir", "SBIR | STTR Tracker", "Weekly", 8, 16, False),
    ("capital", "Investor Digest", "Quarterly · weekly supplement planned", 96, 192, True),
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
    "pending": ("Not implemented", "warning"), "reference": ("Reference only", "neutral"),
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

def boundary_source():
    geometry=json.loads((ROOT / "formation-boundaries.json").read_text())
    return source("Census TIGERweb locality boundaries", "https://tigerweb.geo.census.gov/", "reference",
                  "Bundled map geometry", count=len(geometry["paths"]),
                  note=f'{geometry["source"]}. Shared map layer; no live boundary refresh or collection timestamp is recorded.')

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
    if kind == "ip":
        d=issue["ip"]
        bulk=d.get("bulk_import",{}); weekly=bulk.get("weekly_import",{})
        rows=[source("IP reviewed public evidence","https://patents.google.com/","manual","Reviewed public records",d["reviewed_on"],note="Selected inventory, not a census."),
              source("IP shared SBA award snapshot","https://www.sbir.gov/awards/","snapshot","Existing report snapshot",d["sbir_checked"],note="Reuses SBIR collection."),
              source("IP shared USAspending snapshot","https://www.usaspending.gov/","snapshot","Existing report snapshot",d["spending_checked"],note="Reuses keyword supplement."),
              dict(source("USPTO Open Data Portal","https://data.uspto.gov/",weekly.get("status","permission_required"),"Official weekly XML",weekly.get("checked",""),weekly.get("national_documents_scanned"),"City/state proxy. Requires USPTO API key; missing credentials or failed requests retain existing evidence."),last_success=weekly.get("last_success","")),
              source("PatentsView historical data","https://www.uspto.gov/ip-policy/economic-research/patentsview/data","snapshot" if bulk.get("patentsview") else "pending","Official bulk TSV",note="County FIPS; historical releases require import; applicant-only coverage limited."),
              source("USPTO patent assignments","https://data.uspto.gov/","pending","Bulk data",note="Collector not implemented."),
              source("USPTO trademarks","https://data.uspto.gov/","pending","Bulk data",note="Collector not implemented."),
              source("University technology licensing catalogs",status="pending",method="Public catalog feeds",note="Reviewed announcements included; recurring licensing feed not implemented."),
              source("Virginia SCC business formations","https://cis.scc.virginia.gov/",status="reference",method="Existing report snapshot / exact name matching",note="Reuses dated formation records when available; identity not independently verified.")]
        rows.extend([source("SEC Form D capital activity","https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets",status="reference",method="Existing Investor Digest / exact name matching",note="Reuses reported transactions when available; no separate collection."),source("Regional jobs report",status="reference",method="Existing jobs snapshot / exact name matching",note="Reuses dated advertised employment records where available; not proof of hiring.")])
        for key,name,url in [("nih","NIH RePORTER","https://reporter.nih.gov/"),("nsf","NSF Award Search","https://www.nsf.gov/award-search")]:
            r=d.get("research_sources",{}).get(key,{})
            rows.append(dict(source(name,url,"not_run" if r.get("status","pending")=="pending" else r["status"],"Official API",r.get("checked",""),r.get("count"),"Regional recipient matches; date basis and geography vary by source."),last_success=r.get("last_success","")))
        return rows
    if kind == "sbir":
        d = issue["sbir"]
        c = d["coverage"]
        spending=d.get("spending",{})
        return [dict(source("SBA SBIR/STTR awards", "https://www.sbir.gov/awards/", d["status"], "Official bulk CSV", d["checked"], c.get("va_candidates"), "Monthly upstream files; checked weekly. Counts are Virginia candidate records, not regional totals."),last_success=d.get("last_success","")),
                source("SBIR Census county match", "https://geocoding.geo.census.gov/", "partial" if c.get("va_geocoded",0)<c.get("va_candidates",0) else "collected" if d["last_success"] else "not_run", "Batch geocoding API", c.get("geocoded_at",""), c.get("va_geocoded"), "Exact address county matches only; ZIP proxy coverage is recorded separately."),
                source("Census ZCTA county relationship","https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt",c.get("zcta_status","not_run"),"Official relationship file",c.get("zcta_checked",""),c.get("va_zcta_region"),"Conservative regional ZIP proxy; boundary-crossing ZIPs stay unresolved."),
                dict(source("USAspending SBIR supplement", "https://www.usaspending.gov/", spending.get("status","pending"), "API + reviewed evidence", spending.get("checked",""), len(spending.get("records",[])) if spending else None, "Separate keyword-based award evidence; obligations are not merged with SBA totals."),last_success=spending.get("last_success","")),
                source("NIH RePORTER supplement", "https://reporter.nih.gov/", "pending", "API", note="Planned researcher/award enrichment."),
                source("NSF award supplement", "https://www.nsf.gov/funding/award-search", "pending", "API", note="Planned researcher/award enrichment."),
                source("Virginia SCC business registrations","https://cis.scc.virginia.gov/","pending","Entity matching / registry",note="Planned SBIR company enrichment; not yet joined."),
                source("RBTC / RAMP company records",status="pending",method="Internal data join",note="Planned SBIR membership and accelerator enrichment; not yet joined."),
                source("SBA award data dictionary","https://www.sbir.gov/data-resources/data-dictionary/award","reference","Schema documentation"),
                source("GO Virginia Region 2 definition","https://www.dhcd.virginia.gov/region-two","reference","Geographic reference",note="18 localities; no recurring boundary refresh."),
                source("SBIR/STTR reauthorization law","https://www.govinfo.gov/content/pkg/PLAW-119publ83/html/PLAW-119publ83.htm","reference","Statutory reference"),
                source("Congressional Research Service: authorization lapse","https://www.everycrsreport.com/reports/R48629.html","reference","Policy reference")]
    if kind == "capital":
        d = issue["capital"]
        rate = d["matched"]/d["va"]["filings"] if d["va"]["filings"] else 0
        return [
            source("SEC Form D quarterly archives",d["sources"][0]["url"],"collected","Quarterly ZIP / TSV",d["sec_checked"],d["va"]["filings"],
                   f"Archive coverage: {display_quarters(d['period'])}; {d['archive_count']} published quarters. Virginia filings; a cached replay is not a new check."),
            source("SEC EDGAR incremental filings","https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data",
                   "pending","Daily/full filing index + Form D filings",
                   note="Planned weekly supplement: collect new Form D and D/A filings, deduplicate against the quarterly archive, resolve amendment chains and geocode new addresses. No collector or recurring job is installed."),
            source("U.S. Census Geocoder",d["sources"][2]["url"],"partial" if d["unmatched"] else "collected","Batch geocoding API",d["census_checked"],d["matched"],
                   f"{d['matched']:,} of {d['va']['filings']:,} statewide filings matched ({rate:.1%}); {d['unmatched']:,} unresolved. {d['region']['filings']:,} matched Region 2 filings. Quarterly baseline; weekly matching of new filings is planned."),
            source("SEC Form D data dictionary",d["sources"][1]["url"],"reference","Schema documentation",
                   note="Reference for archive schema and reported amounts; no independent refresh schedule."),
            boundary_source(),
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
                       note="Direct collection health is not recorded here."),
                boundary_source()]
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
    if kind in {"capital","sbir","ip"}:
        assessment = issue.get("source_health","unverified")
        states={r["status"] for r in rows}
        if assessment=="failed" or states & {"failed","error"}:
            return "failed"
        if assessment=="partial" or states & {"partial","pending","not_collected","not_run","needs_review","permission_required"}:
            return "partial"
        return assessment if assessment in {"healthy","unverified"} else "unverified"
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
        if not entry and kind in {"legislative", "capital", "sbir", "ip"}:  # As-needed or not yet included in the rollup schema.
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

def render_capital_operations(d):
    va=d["va"]["filings"]
    rate=d["matched"]/va if va else 0
    tx=d.get("transactions")
    metrics=[
        ("Archive coverage", f"{display_quarters(d['period'])} · {d['archive_count']} quarters"),
        ("Edition quarter", display_quarters(d["latest_quarter"])),
        ("Statewide filing records", f"{va:,}"),
        ("Geographic match coverage", f"{d['matched']:,} / {va:,} ({rate:.1%}) · {d['unmatched']:,} unresolved"),
        ("Matched Region 2 filing records", f"{d['region']['filings']:,}"),
        ("Last SEC archive check", d["sec_checked"]),
        ("Last recorded Census response", d["census_checked"]),
    ]
    if tx:
        metrics.extend([
            ("Quarterly transaction ranking", f"{tx['va_eligible']:,} statewide / {tx['region_eligible']:,} Region 2 eligible offerings"),
            ("Unresolved / ambiguous amendment chains", f"{tx['unresolved_amendments']:,} unresolved amendments · {tx['ambiguous_chains']:,} ambiguous chains"),
        ])
    if d.get("locality_periods"):
        metrics.append(("Locality views", " · ".join(label for key,label in (("5yr","5 yr"),("3yr","3 yr"),("1yr","1 yr (default)"),("6m","6 mo"),("3m","3 mo")) if key in d["locality_periods"])))
    cells="".join(f'<tr><th scope="row">{escape(label)}</th><td>{escape(value)}</td></tr>' for label,value in metrics)
    return ('<h3>Investor Digest operations</h3>'
            '<p class="admin-notice"><strong>Quarterly edition:</strong> '
            +badge("collected")+' Published baseline; freshness measured from the edition publication date (96/192 days). '
            '<strong>Weekly supplement:</strong> '+badge("pending")+' No collection, publication or recurring job is recorded. '
            'Planned weekly thresholds are greater than 8 and 16 days after the pipeline goes live.</p>'
            '<div class="table-scroll" tabindex="0" role="region" aria-label="Investor Digest operational coverage"><table class="admin-capital-ops"><tbody>'+cells+'</tbody></table></div>'
            '<p class="admin-notice">Coverage is measured from the approved publication snapshot, not live scheduler telemetry. The locality map and transaction rankings are derived outputs, not independent sources. Regional counts represent verified address matches only. Zero eligible regional transactions is not proof of zero regional investment.</p>')

def render_sbir_operations(d):
    c=d.get("coverage",{}); spending=d.get("spending",{})
    n=c.get("va_candidates"); unresolved=c.get("va_unresolved")
    coverage=(f"{n-unresolved:,} / {n:,} classified" if n is not None and unresolved is not None else "Not recorded")
    metrics=[
        ("SBA last successful collection",d.get("last_success") or "Not recorded"),
        ("SBA upstream file last modified",d.get("source_modified") or "Not recorded"),
        ("Virginia geographic coverage",coverage),
        ("Exact address matches",str(c.get("va_geocoded","—"))),
        ("ZIP/ZCTA proxy · Region 2",str(c.get("va_zcta_region","—"))),
        ("ZIP/ZCTA proxy · outside Region 2",str(c.get("va_zcta_outside","—"))),
        ("Unresolved Virginia records",str(c.get("va_unresolved","—"))),
        ("Conflicting award IDs excluded",str(c.get("conflicting_ids","—"))),
        ("USAspending last successful check",spending.get("last_success") or "Not recorded"),
        ("USAspending API candidates",str(spending.get("api_count","—"))),
    ]
    cells="".join(f'<tr><th scope="row">{escape(label)}</th><td>{escape(value)}</td></tr>' for label,value in metrics)
    return ('<h3>SBIR | STTR Tracker operations</h3><p><a href="/landscape-reports/sbir/">Open tracker</a> · Weekly digest and tracker share the same collection pipeline.</p>'
            '<div class="table-scroll" tabindex="0" role="region" aria-label="SBIR/STTR operational coverage"><table class="admin-capital-ops"><tbody>'+cells+'</tbody></table></div>'
            '<p class="admin-notice">Geographic classification includes ZIP estimates; award-source completeness is not established. Reference and planned sources are distinguished from active collectors. Source health and freshness use recorded publication data, not live GitHub Actions telemetry.</p>')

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
                render_capital_operations(issue["capital"]) if kind == "capital" else
                render_sbir_operations(issue["sbir"]) if kind == "sbir" else "")
        refresh = (issue.get("employment",{}).get("collected_at") if kind == "employment" else
                   issue.get("event_coverage",{}).get("novi",{}).get("checked_at") if kind == "events" else
                   issue.get("qcew",{}).get("monthly_checked") if kind == "qcew" else
                   issue.get("formations",{}).get("snapshot") if kind == "formations" else
                   issue.get("capital",{}).get("sec_checked") if kind == "capital" else
                   issue.get("sbir",{}).get("last_success") if kind == "sbir" else None)
        refresh_label = "Last SEC archive check" if kind == "capital" else "Last recorded data refresh"
        refresh_note = f'<small>{refresh_label}: {escape(refresh)}</small>' if refresh else ""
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
    return ('<link rel="stylesheet" href="/landscape-reports/admin.css?v=5">'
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
            + "".join(cards) + render_source_monitor(issues, report_type, sources_for, REPORTS, STATUS, badge) + render_automation_monitor() + '<script src="/landscape-reports/admin.js?v=5" defer></script><script src="/landscape-reports/automation.js?v=2" defer></script>')
