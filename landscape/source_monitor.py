"""Source-level operational inventory from approved provenance and configured sources.

No collection is performed here. A citation, directory, or snapshot-wide date
without a successful collection status is not evidence of a successful check.
"""
from datetime import datetime
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "source_monitor_config.json").read_text())
GOOD = {"healthy","snapshot","collected","imported","updated","unchanged"}
SUCCESS = GOOD | {"partial"}
ATTEMPT = SUCCESS | {"failed","error"}
PRIORITY = {"failed":5,"error":5,"partial":4,"feed_required":4,"permission_required":4,
            "needs_review":4,"pending":4,"not_run":4,"not_collected":4,"unverified":3,
            "unknown":2,"cited":1,"manual":1,"directory":1,"as_needed":1}

def identity(row, kind):
    url = row["url"]
    host = (urlsplit(url).hostname or "").lower()
    path = urlsplit(url).path
    if kind == "employment":
        return "jobs:"+url.rstrip("/"), row["name"]
    if kind in {"capital","formations"} and row["name"] == "Census TIGERweb locality boundaries":
        return "census-tigerweb", row["name"]
    if kind == "ip":
        return "ip:"+row["name"],row["name"]
    if kind == "sbir":
        return "sbir:"+row["name"],row["name"]
    if kind == "capital":
        key = {
            "SEC Form D quarterly archives":"sec-form-d",
            "SEC EDGAR incremental filings":"sec-edgar",
            "U.S. Census Geocoder":"census-geocoder",
            "SEC Form D data dictionary":"sec-form-d-dictionary",
        }[row["name"]]
        return key,row["name"]
    if kind == "legislative":
        return "legislative-email", "Legislative correspondence"
    if kind == "events":
        return ("novi-calendar","Novi public calendar") if url else ("slack-events","Slack partner events")
    if kind == "formations":
        return ("mapper","Membership Mapper") if host == "membership.bobbert.com" else ("scc","Virginia SCC")
    for provider in CONFIG["providers"]:
        if any(host == h or host.endswith("."+h) for h in provider["hosts"]) and path.startswith(provider.get("path_prefix","")):
            return provider["id"],provider["name"]
    # Research citations on a common publisher host are grouped; distinct job
    # boards and all other independently collected endpoints retain their identity.
    if kind in {"nofo","startup"} and host:
        return "research:"+host.removeprefix("www."),host.removeprefix("www.")
    return "url:"+url.rstrip("/"),row["name"]

def method_policy(kind, row, key):
    if kind == "employment":
        method = row["method"]
        if row["status"] == "directory" or method == "Referral directory":
            return "Referral directory","unscheduled"
        if row["status"] == "imported":
            return "Provider CSV import","weekly"
        if method == "Provider feed needed":
            return "Feed needed","weekly"
        if method == "Authorized export needed":
            return "Authorized export needed","weekly"
        return "Web scrape","weekly"
    if kind == "events":
        return ("Read-only API","weekly") if key == "novi-calendar" else ("Reviewed Slack inventory","weekly")
    if key == "census-tigerweb":
        return "Bundled map geometry","unscheduled"
    if kind == "formations":
        return ("Data snapshot import","monthly") if key == "mapper" else ("Upstream registry","monthly")
    if kind == "qcew":
        return ("Official CSV / API","monthly") if key == "bls-qcew" else ("Reference","unscheduled")
    if kind == "ip":
        return row["method"], ("quarterly" if row["name"]=="PatentsView historical data" else "weekly_planned" if row["name"] in {"USPTO Open Data Portal","NIH RePORTER","NSF Award Search"} or row["status"]=="pending" else "unscheduled")
    if kind == "sbir":
        return row["method"], ("weekly" if row["name"] in {"SBA SBIR/STTR awards","USAspending SBIR supplement"} else "unscheduled" if row["status"]=="reference" or row["name"] in {"SBIR Census county match","Census ZCTA county relationship"} else "weekly_planned")
    if kind == "capital":
        return {
            "sec-form-d":("Quarterly ZIP / TSV","quarterly"),
            "sec-edgar":("Daily/full index + filing documents","weekly_planned"),
            "census-geocoder":("Batch geocoding API","quarterly"),
            "sec-form-d-dictionary":("Schema documentation","unscheduled"),
        }[key]
    if kind == "legislative":
        return "Email / manual","as_needed"
    return "Research automation","weekly"

def day_stamp(value):
    if not value:
        return ""
    try:
        if len(value) == 10:
            return datetime.fromisoformat(value).date().isoformat()
        dt = datetime.fromisoformat(value.replace("Z","+00:00"))
        if dt.tzinfo is None:
            return ""
        return dt.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    except (ValueError,TypeError):
        return ""

def normalize(kind, issue, row):
    key, name = identity(row,kind)
    method, policy = method_policy(kind,row,key)
    state = row["status"]
    checked = row["checked"]
    if kind == "legislative":
        state = "as_needed"
    elif kind == "qcew" and key == "bls-qcew" and row["method"] == "Official CSV":
        # The monthly_checked field records the CSV observation check, not
        # an individual HTTP attempt. Do not treat an unverified issue as success.
        if issue["qcew"].get("status") not in {"updated","unchanged"}:
            state, checked = "unverified",""
    if state == "snapshot" and not checked:
        state = "unverified"
    success = checked if state in SUCCESS and day_stamp(checked) else ""
    if kind=="sbir" and day_stamp(row.get("last_success","")):
        success=max(success,row["last_success"])
    # Jobs snapshot timestamps are batch-level. Only result statuses that
    # actually imply an attempt may use the date, not referral/permission rows.
    attempt = checked if state in ATTEMPT and day_stamp(checked) else ""
    health = "healthy" if state in GOOD else ("unverified" if state in {"cited","unknown","manual"} else state)
    return dict(key=key,name=name,method=method,policy=CONFIG["source_policies"].get(key,policy),
                health=health,attempt=attempt,success=success,count=row["count"],
                url=row["url"],note=row["note"],label=row["name"])

def registry(issues, report_type, sources_for):
    latest = {}
    all_obs = {}
    active = {}
    for day,slug,issue in issues:
        kind = report_type(issue)
        if kind not in {"nofo","startup","formations","employment","qcew","events","legislative","capital","sbir"}:
            continue
        is_latest = kind not in latest
        if is_latest:
            latest[kind]=(day,slug)
        for raw in sources_for(kind,issue):
            obs=normalize(kind,issue,raw)
            key=obs["key"]
            all_obs.setdefault(key,[]).append(obs)
            if is_latest:
                active.setdefault(key,[]).append((kind,obs))
    # Configured job sources are still visible if a future snapshot omits them.
    if "employment" in latest:
        for s in json.loads((ROOT/"jobs/sources.json").read_text()):
            key="jobs:"+s["url"].rstrip("/")
            if key in active:
                continue
            raw=dict(name=s["name"],url=s["url"],status="directory" if s["mode"]=="directory" else "not_run",
                     method={"directory":"Referral directory","feed":"Provider feed needed","restricted":"Authorized export needed"}.get(s["mode"],"Web scrape"),
                     checked="",count=None,note="Configured source missing from latest coverage snapshot.")
            active[key]=[("employment",normalize("employment",{},raw))]
    out=[]
    for key,observations in active.items():
        kinds=sorted(set(kind for kind,_ in observations))
        entries=[o for _,o in observations]
        # Actual result takes precedence over reference-only rows in the same
        # provider group; penalties from real outcomes are preserved.
        actual=[o for o in entries if o["health"] not in {"unverified","as_needed","directory","reference"}]
        chosen=max(actual or entries,key=lambda o:PRIORITY.get(o["health"],0))
        past=all_obs.get(key,[])
        latest_attempt=max((o["attempt"] for o in past),default="")
        latest_success=max((o["success"] for o in past),default="")
        # A source can have several referenced documents, not multiple collectors.
        # Never sum counts across documents or dependent reports.
        links=list(dict.fromkeys((o["label"],o["url"]) for o in entries if o["url"]))
        notes=list(dict.fromkeys(o["note"] for o in entries if o["note"]))
        out.append(dict(chosen, reports=kinds, links=links, notes=notes,
                        attempt=latest_attempt, success=latest_success))
    return sorted(out,key=lambda r:(r["name"].casefold(),r["key"]))

def render_source_monitor(issues, report_type, sources_for, reports, status, badge):
    rows=registry(issues,report_type,sources_for)
    report_labels={r[0]:r[1] for r in reports}
    labels={r[0]:r[1] for r in reports if r[0]!="executive"}
    options="".join(f'<option value="{k}">{escape(v)}</option>' for k,v in labels.items())
    content=[]
    for r in rows:
        p=CONFIG["cadences"][r["policy"]]
        stale=p["stale"]
        day=day_stamp(r["success"])
        fresh="As needed" if stale==0 else "Not scheduled" if stale is None else "Unverified"
        report_links=" · ".join(f'<a class="admin-report-link" href="#admin-report-{k}">{escape(report_labels[k])}</a>' for k in r["reports"])
        links="".join(f'<li><a href="{escape(u,quote=True)}">{escape(n)}</a></li>' for n,u in r["links"])
        notes="".join(f'<p>{escape(n)}</p>' for n in r["notes"])
        health=r["health"]
        health_label,tone=status.get(health,(health,"neutral"))
        count="Not recorded" if r["count"] is None else str(r["count"])
        details=(f'<details class="admin-source-detail"><summary>{escape(r["name"])}</summary>'
                 f'<dl><dt>Last recorded attempt</dt><dd>{escape(r["attempt"] or "Not recorded")}</dd>'
                 f'<dt>Last successful collection</dt><dd>{escape(r["success"] or "Not recorded")}</dd>'
                 f'<dt>Records in latest snapshot</dt><dd>{count}</dd>'
                 '<dt>Upstream release date</dt><dd>Not recorded</dd></dl>'+notes+
                 (f'<ul class="admin-source-links">{links}</ul>' if links else '')+'</details>')
        content.append(f'<tr class="admin-source-row" data-key="{escape(r["key"],quote=True)}" data-date="{day}" '
                       f'data-stale="{stale if stale is not None else -1}" data-rotten="{p["rotten"] if stale is not None else -1}" '
                       f'data-inclusive="{int(p["inclusive"])}" data-health="{escape(health)}" data-tone="{tone}" '
                       f'data-reports="{" ".join(r["reports"])}" data-name="{escape(r["name"],quote=True)}" '
                       f'data-method="{escape(r["method"],quote=True)}" data-health-label="{escape(health_label,quote=True)}">'
                       f'<th scope="row">{details}</th><td>{escape(r["method"])}<small>{p["label"]}</small></td>'
                       f'<td><span class="admin-freshness admin-badge neutral">{fresh}</span><small class="admin-age"></small></td>'
                       f'<td>{badge(health)}</td><td>{report_links}</td></tr>')
    headers="".join(f'<th scope="col" aria-sort="{("ascending" if key=="name" else "none")}"><button type="button" data-source-sort="{key}">{label}<span aria-hidden="true"> ↕</span></button></th>' for key,label in
                    [("name","Source"),("method","Ingestion / cadence"),("freshness","Freshness"),("health","Health"),("reports","Used in Reports")])
    return ('<section class="admin-source-monitor" aria-labelledby="admin-source-heading">'
            '<div class="admin-toolbar"><h2 id="admin-source-heading">Source Health</h2></div>'
            '<p class="admin-notice">Current direct sources and configured inputs, grouped by provider or independent collector. '
            'Freshness is based on the last recorded successful collection (including partial results), not the publication date. '
            'Batch dates are not individual run timestamps. Research citations without collection records are Unverified. '
            'The Executive Briefing uses these sources indirectly through its component reports.</p>'
            '<div class="admin-source-filters"><label>Search sources<input id="admin-source-query" type="search" placeholder="Source, method, report…"></label>'
            f'<label>Used in report<select id="admin-source-report"><option value="">All reports</option>{options}</select></label>'
            '<label>Status<select id="admin-source-filter"><option value="all">All sources</option><option value="attention">Needs attention</option>'
            '<option value="fresh">Fresh</option><option value="unverified">Unverified</option></select></label></div>'
            f'<p class="admin-source-count" id="admin-source-results" aria-live="polite">{len(rows)} sources</p>'
            '<div class="table-scroll" tabindex="0" role="region" aria-label="Source health table"><table class="admin-source-table"><thead><tr>'
            +headers+'</tr></thead><tbody id="admin-source-rows">'+''.join(content)+'</tbody></table></div>'
            '<p id="admin-source-empty" hidden>No sources match your filters.</p></section>')
