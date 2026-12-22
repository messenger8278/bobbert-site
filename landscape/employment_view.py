"""Render approved job-posting metadata; no claims of verified vacancies."""
from collections import Counter
from datetime import datetime
from html import escape
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

STATUS = {
    "partial": "Collected · partial", "imported": "Provider export",
    "feed_required": "Feed needed", "permission_required": "Permission needed",
    "directory": "Referral directory", "needs_review": "Needs review",
    "error": "Collection error", "not_run": "Not collected",
}

def esc(value):
    return escape(str(value), quote=True)

def safe_url(value):
    u = urlsplit(value)
    return u.scheme in ("https", "http") and bool(u.hostname) and not u.username and not u.password

def validate_employment(data):
    datetime.fromisoformat(data["collected_at"])
    ids=set()
    coverage_ids=set()
    for s in data["coverage"]:
        if s["id"] in coverage_ids or not safe_url(s["url"]) or s["status"] not in STATUS:
            raise ValueError("Invalid employment coverage entry")
        if s["count"] is not None and (type(s["count"]) is not int or s["count"] < 0):
            raise ValueError("Invalid employment count")
        if s["status"] in ("partial", "imported") and s["count"] is None:
            raise ValueError("Missing raw posting count")
        coverage_ids.add(s["id"])
    for j in data["postings"]:
        if not j["title"].strip() or not j["id"].strip() or j["id"] in ids or not j["sources"]:
            raise ValueError("Invalid or duplicate employment posting")
        ids.add(j["id"])
        for s in j["sources"]:
            if s["id"] not in coverage_ids or not safe_url(s["url"]):
                raise ValueError("Invalid posting source")

def posted(value):
    if not value: return "—"
    try: return datetime.fromisoformat(value).strftime("%b %d, %Y")
    except ValueError: return value

def salary(value):
    match=re.fullmatch(r"USD ([\d.,]+)(?:–([\d.,]+))? (YEAR|HOUR|MONTH|WEEK|DAY)", value)
    if not match: return value or "—"
    def dollars(n):
        x=float(n.replace(",",""))
        return f"${x:,.2f}" if match.group(3)=="HOUR" else f"${x:,.0f}"
    low,high,unit=match.groups()
    return dollars(low)+("–"+dollars(high) if high else "")+"/"+{"YEAR":"yr","HOUR":"hr","MONTH":"mo","WEEK":"wk","DAY":"day"}[unit]

def options(values, placeholder):
    return f'<option value="">{esc(placeholder)}</option>'+''.join(
        f'<option value="{esc(value)}">{esc(label)}</option>' for value,label in values)

def render_employment(data):
    validate_employment(data)
    jobs=data["postings"]
    local=[j for j in jobs if not j["locality"].startswith("Review")]
    counts=Counter(j["locality"] for j in local)
    employers=Counter(j["employer"] for j in local if j["employer"])
    coverage=data["coverage"]
    collected=[s for s in coverage if s["status"] in ("partial","imported")]
    raw=sum(s["count"] for s in collected)
    snapshot=datetime.fromisoformat(data["collected_at"]).astimezone(ZoneInfo("America/New_York"))
    as_of=snapshot.strftime("%B %d, %Y at %I:%M %p ET")
    locality_rows="".join(f'<tr><th scope="row">{esc(name)}</th><td>{count}</td></tr>' for name,count in counts.most_common())
    employer_rows="".join(f'<tr><th scope="row">{esc(name)}</th><td>{count}</td></tr>' for name,count in employers.most_common(6))
    locality_options=options(sorted((x,x) for x in {j["locality"] for j in jobs}), "All locations")
    source_options=options([(s["id"],s["name"]) for s in collected], "All sources")
    rows=[]
    for j in sorted(jobs,key=lambda j:(j["locality"],j["employer"].casefold(),j["title"].casefold())):
        source_links=" · ".join(f'<a href="{esc(s["url"])}">{esc(s["name"])}</a>' for s in j["sources"])
        inferred=any(s["id"]=="downtown-roanoke" for s in j["sources"])
        location=esc(j["location"] or "—")+(" <small>City/county not verified</small>" if inferred else "")
        rows.append(f'<tr data-locality="{esc(j["locality"])}" data-sources="{esc(" ".join(s["id"] for s in j["sources"]))}">'
                    f'<th scope="row">{esc(j["title"])}</th><td>{esc(j["employer"] or "—")}</td><td>{location}</td>'
                    f'<td>{esc(posted(j["posted"]))}</td><td>{esc(salary(j["salary"]))}</td><td>{source_links}</td></tr>')
    source_rows="".join(f'<tr><th scope="row"><a href="{esc(s["url"])}">{esc(s["name"])}</a></th>'
                        f'<td>{esc(STATUS[s["status"]])}</td><td>{s["count"] if s["count"] is not None else "—"}</td></tr>' for s in coverage)
    return f"""
<link rel="stylesheet" href="/landscape-reports/employment.css?v=1">
<section class="block employment-section">
<h2>Employment snapshot</h2>
<p><strong>Collected:</strong> {esc(as_of)} · <a href="#sources-tracker"><strong>Sources Tracker</strong></a>.</p>
<p>Preliminary baseline; coverage is limited to the boards successfully collected. Counts are observed advertisements after deduplication, not verified open vacancies, hires or total regional employment.</p>
<div class="employment-metrics">
<div><strong>{len(local)}</strong><span>Region 2 postings</span></div>
<div><strong>{len(collected)} / {len(coverage)}</strong><span>Sources collected / registered</span></div>
<div><strong>{len(employers)}</strong><span>Distinct reported employer names</span></div>
<div><strong>{raw}</strong><span>Raw postings before deduplication</span></div>
</div>
<p class="sources">{data.get("withheld_location_review", len(jobs)-len(local))} postings need geographic review and are not included in the regional total. Downtown Roanoke entries are attributed to the board's Roanoke service area; exact worksite and listing age are not verified. No week-over-week change is calculated for this first snapshot.</p>
<div class="employment-summary">
<div><h3>Observed postings by area</h3><div class="employment-mini-table"><table><thead><tr><th scope="col">Area</th><th scope="col">Postings</th></tr></thead><tbody>{locality_rows}</tbody></table></div></div>
<div><h3>Employers with the most postings</h3><div class="employment-mini-table"><table><thead><tr><th scope="col">Employer</th><th scope="col">Postings</th></tr></thead><tbody>{employer_rows}</tbody></table></div></div>
</div></section>
<section class="block employment-section">
<h2>Job listings</h2>
<p>Search observed job titles, employers or locations. Follow source links to confirm the opportunity and apply.</p>
<div class="employment-filters" id="employment-filters" hidden>
<label>Search<input id="employment-search" type="search" placeholder="Title, employer, location"></label>
<label>Location<select id="employment-locality">{locality_options}</select></label>
<label>Source<select id="employment-source">{source_options}</select></label>
<button id="employment-reset" type="button">Clear filters</button></div>
<p id="employment-results" role="status" aria-live="polite">{len(jobs)} postings</p>
<div class="table-scroll employment-table" role="region" aria-label="Observed job postings" tabindex="0"><table>
<thead><tr><th scope="col">Job title</th><th scope="col">Employer</th><th scope="col">Location</th><th scope="col">Posted</th><th scope="col">Salary</th><th scope="col">Source</th></tr></thead>
<tbody id="employment-postings">{''.join(rows)}</tbody></table></div>
<p class="sources">— indicates information not extracted from the listing, not an absence of salary or a posting date. Duplicate listings may remain. Locality and employer counts reflect collected records only.</p>
</section>
<section class="block employment-section" id="sources-tracker">
<h2>Sources Tracker</h2>
<p>Counts below are raw advertisements from each source and can overlap. Uncollected sources are not counted as zero. Referral directories link to other destinations rather than contributing distinct listings.</p>
<div class="table-scroll" role="region" aria-label="Sources Tracker" tabindex="0"><table>
<thead><tr><th scope="col">Source</th><th scope="col">Collection status</th><th scope="col">Raw postings</th></tr></thead><tbody>{source_rows}</tbody></table></div>
</section>
<script src="/landscape-reports/employment.js?v=1" defer></script>
"""
