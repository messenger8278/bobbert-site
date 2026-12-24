"""Render a persistent SBIR/STTR tracker and immutable weekly digest editions."""
from collections import Counter
from datetime import date
from html import escape
import json
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from sbir_collect import PORTAL, minus_months, week_of

ROOT=Path(__file__).resolve().parent
TRACKER="/landscape-reports/sbir/"
FIPS={"51005":"Alleghany","51009":"Amherst","51011":"Appomattox","51019":"Bedford","51023":"Botetourt","51031":"Campbell","51045":"Craig","51063":"Floyd","51067":"Franklin","51071":"Giles","51121":"Montgomery","51155":"Pulaski","51161":"Roanoke County","51580":"Covington","51680":"Lynchburg","51750":"Radford","51770":"Roanoke City","51775":"Salem"}

def money(cents): return f"${cents/100:,.0f}"
def quarter(day): return f"{day.year} Q{(day.month-1)//3+1}"
def qstart(day): return date(day.year,3*((day.month-1)//3)+1,1)
def summary(rows):
    local=[r for r in rows if r["recipient_region2"]]
    external=[r for r in rows if not r["recipient_region2"] and r["partner_region2"]]
    return dict(awards=len(local),companies=len({r["company_key"] for r in local}),
                dollars=sum(r["amount_cents"] for r in local if r["amount_cents"] is not None),
                missing_amount=sum(r["amount_cents"] is None for r in local),external=len(external),
                external_dollars=sum(r["amount_cents"] for r in external if r["amount_cents"] is not None),
                pi_names=len({(r["company_key"],r["pi"].casefold()) for r in local+external if r["pi"]}))
def period_rows(rows,start,end):
    return [r for r in rows if r["date"] and start.isoformat()<=r["date"]<=end.isoformat()]
def quarter_data(state):
    if not state["last_success"]: return None
    day=date.fromisoformat(state["last_success"])
    return dict(label=quarter(day),**summary(period_rows(state["rows"],qstart(day),day)))

def digest(state,day):
    q=quarter_data(state)
    if state["status"]=="not_run": lead="Awaiting the first federal award collection. No award totals are available yet."
    elif state["status"]=="failed": lead="The latest source check failed. The tracker retains the last successfully collected snapshot; no new activity is asserted."
    elif state["baseline"]: lead="Initial regional baseline established. Historical records are not counted as new weekly discoveries."
    else: lead=f'{len(state["new_ids"])} newly discovered awards and {len(state["changed_ids"])} amended records in this reporting week. Discovery dates can differ from award dates.'
    rows=[dict(r,change="Newly discovered" if r["id"] in state["new_ids"] else "Changed") for r in state["rows"] if r["id"] in set(state["new_ids"]+state["changed_ids"])]
    return dict(report_type="sbir",title="SBIR/STTR Digest | Region 2",
                summary=lead,lead=lead,items=[],source_health="failed" if state["status"]=="failed" else "partial",
                sbir=dict(checked=state["checked"],last_success=state["last_success"],status=state["status"],coverage=state["coverage"],quarter=q,changes=rows,baseline=state["baseline"],as_of=day.isoformat()))

def validate_sbir(d):
    if d["status"] not in {"not_run","failed","collected","unchanged"}: raise ValueError("Invalid SBIR status")
    if not d["last_success"] and d["quarter"] is not None: raise ValueError("SBIR totals without collection")
    for r in d["changes"]:
        if not r["recipient_region2"] and not r["partner_region2"]: raise ValueError("Non-regional SBIR row")

def metrics(q):
    if q is None: return '<p class="sources">Not yet collected. Totals are unavailable, not zero.</p>'
    return '<div class="sbir-metrics">'+''.join(f'<div><small>{escape(label)}</small><strong>{escape(str(value))}</strong></div>' for label,value in [
        ("Regional recipient awards",q["awards"]),("Regional award recipients",q["companies"]),("Regional award value",money(q["dollars"])),("External awards with regional STTR partner",q["external"])])+'</div>'+ (f'<p class="sources">{q["missing_amount"]} regional award(s) missing reported amounts.</p>' if q["missing_amount"] else "")

def link(r):
    return PORTAL+"?"+urlencode({"company_name":r["company"]})
def safe_website(value):
    if value and "://" not in value: value="https://"+value
    try:
        return value if urlsplit(value).scheme in {"http","https"} and urlsplit(value).hostname else ""
    except ValueError:
        return ""
def award_table(rows, searchable=False):
    controls=('<div class="archive-filters"><label>Search awards<input id="sbir-search" type="search" placeholder="Company, researcher, agency, technology…"></label><label>Regional connection<select id="sbir-scope"><option value="">All connections</option><option value="recipient">Regional recipient</option><option value="partner">External recipient / regional partner</option></select></label><label>Phase<select id="sbir-phase"><option value="">All phases</option><option>Phase I</option><option>Phase II</option></select></label></div><p id="sbir-count" role="status"></p>' if searchable else "")
    out=[]
    for r in rows:
        scope="recipient" if r["recipient_region2"] else "partner"
        region=FIPS.get(r["county_fips"],"") if scope=="recipient" else "External recipient"
        web=safe_website(r["website"])
        company=f'<a href="{escape(web,quote=True)}">{escape(r["company"])}</a>' if web else escape(r["company"])
        day=r["date"] or ("FY "+r["fiscal_year"]+" · date unavailable")
        cells=[f'{escape(day)}<br><small>{escape(r.get("change",""))}</small>',f'<strong>{company}</strong>{escape(r["city"]+", "+r["state"])}<br><small>{escape(region)}</small>',
               f'<strong>{escape(r["title"])}</strong><small>{escape(r["keywords"])}</small><p class="sources"><a href="{escape(link(r),quote=True)}">SBIR.gov award search</a></p>',
               escape(r["agency"]+" · "+r["program"]+" · "+r["phase"]),money(r["amount_cents"]) if r["amount_cents"] is not None else "Not reported",
               escape(r["pi"] or "Not reported"),escape(r["institution"] or "Not reported")]
        out.append(f'<tr data-scope="{scope}" data-phase="{escape(r["phase"],quote=True)}">'+''.join(f'<td>{x}</td>' for x in cells)+'</tr>')
    if not out: return '<p>No records to display.</p>'
    return controls+'<div class="table-scroll" tabindex="0" role="region" aria-label="Award inventory"><table'+(' id="sbir-awards"' if searchable else '')+'><thead><tr>'+''.join(f'<th>{s}</th>' for s in ["Award date","Company / location","Project","Agency / phase","Reported award value","Principal investigator","Research institution"])+'</tr></thead><tbody>'+''.join(out)+'</tbody></table></div>'+('<script src="/landscape-reports/sbir-filter.js" defer></script>' if searchable else "")

def render_digest(d):
    out=['<link rel="stylesheet" href="/landscape-reports/sbir.css">',f'<p class="sources">Reporting week beginning {week_of(date.fromisoformat(d["as_of"]))} · edition as of {escape(d["as_of"])}</p>',f'<p><a href="{TRACKER}">Open SBIR/STTR Intelligence Tracker →</a></p>']
    q=d["quarter"]
    out.append('<section class="block"><h2>Quarterly context'+(" | "+escape(q["label"]) if q else "")+'</h2>'+metrics(q)+'</section>')
    out.append('<section class="block"><h2>New and changed awards</h2>')
    if d["status"] in {"failed","not_run"}: out.append('<p>Weekly changes cannot be verified until collection succeeds.</p>')
    elif d["baseline"]: out.append('<p>Baseline edition; see the tracker for the complete inventory.</p>')
    elif not d["changes"]: out.append('<p>No new or changed records were found in the checked source this week.</p>')
    else: out.append(award_table(d["changes"]))
    out.append('</section><section class="block"><h2>What Is RBIA/RBTC Doing</h2><p>Use the tracker to identify potential commercialization support and follow up with relevant awardees. No specific staff outreach is asserted.</p><h2>RBIA/RBTC Member Plays</h2><p>Explore award recipients, research partners and relevant technologies for potential collaboration, supplier relationships or commercialization support.</p></section>')
    out.append('<p class="sources">Source: <a href="'+PORTAL+'">SBA SBIR/STTR award database</a>. Reporting may lag; award value is not cash received. External collaborator awards are not counted as regional award dollars.</p>')
    return "".join(out)

def map_view(rows):
    counts=Counter(r["county_fips"] for r in rows if r["recipient_region2"])
    geometry=json.loads((ROOT/"formation-boundaries.json").read_text())
    peak=max(counts.values(),default=1)
    paths=[]
    for fips,path in geometry["paths"].items():
        n=counts[fips]
        opacity=.13+.8*n/peak if peak else .13
        paths.append(f'<path d="{escape(path,quote=True)}" fill="var(--ink)" fill-opacity="{opacity:.3f}" stroke="var(--bg)" stroke-width="1"><title>{escape(FIPS.get(fips,fips))}: {n} awards</title></path>')
    return f'<svg role="img" aria-label="Region 2 regional recipient award counts by locality" viewBox="{geometry["viewBox"]}" style="width:100%;max-width:520px;height:auto">'+''.join(paths)+'</svg><div class="table-scroll"><table><thead><tr><th>Locality</th><th>Quarter-to-date awards</th></tr></thead><tbody>'+''.join(f'<tr><td>{escape(FIPS[f])}</td><td>{counts[f]}</td></tr>' for f in sorted(FIPS,key=lambda f:(-counts[f],FIPS[f])))+'</tbody></table></div>'

def rollup(rows,field,label):
    groups=Counter(r[field] for r in rows if r[field])
    if not groups: return '<p>No reported '+label.lower()+'.</p>'
    return '<div class="table-scroll"><table><thead><tr><th>'+escape(label)+'</th><th>Award records</th></tr></thead><tbody>'+''.join(f'<tr><td>{escape(k)}</td><td>{v}</td></tr>' for k,v in groups.most_common())+'</tbody></table></div>'

def company_profiles(rows):
    groups={}
    for r in rows: groups.setdefault(r["company_key"],[]).append(r)
    out=[]
    for records in sorted(groups.values(),key=lambda a:(-len(a),a[0]["company"])):
        name=records[0]["company"]
        phases={r["phase"] for r in records}
        pi=sorted({r["pi"] for r in records if r["pi"]})
        partners=sorted({r["institution"] for r in records if r["institution"]})
        out.append('<tr><th>'+escape(name)+'</th><td>'+str(len(records))+'</td><td>'+escape(", ".join(sorted(phases)))+'</td><td>'+escape("; ".join(pi) or "Not reported")+'</td><td>'+escape("; ".join(partners) or "Not reported")+'</td></tr>')
    return '<div class="table-scroll"><table><thead><tr><th>Company</th><th>Awards</th><th>Phases observed</th><th>Named investigators</th><th>Research partners</th></tr></thead><tbody>'+''.join(out)+'</tbody></table></div>'

def render_tracker(state, latest_slug):
    out=['<link rel="stylesheet" href="/landscape-reports/sbir.css"><h1>SBIR/STTR Intelligence Tracker | Region 2</h1><p class="intro">Federal small-business research awards and regional research partnerships. Quarterly focus, rolling 24-month inventory.</p>']
    if latest_slug: out.append(f'<p><a href="/landscape-reports/{escape(latest_slug)}/">Latest weekly digest →</a></p>')
    if not state["last_success"]:
        out.append('<section class="block"><h2>Awaiting source collection</h2><p>No verified records or totals are available. This tracker will populate following the first successful SBA award import.</p></section>')
    else:
        day=date.fromisoformat(state["last_success"])
        if state["status"]=="failed": out.append('<p class="best-move">Latest collection failed; displaying last verified snapshot.</p>')
        rows=state["rows"]; qr=period_rows(rows,qstart(day),day)
        out.append(f'<p class="sources">Last successful source check: {day.isoformat()}. Dated award inventory: {minus_months(day,24)} through {day}.</p>')
        out.append(f'<section class="block"><h2>Quarter-to-date | {quarter(day)}</h2>'+metrics(summary(qr))+'</section>')
        out.append('<section class="block"><h2>Regional award activity by locality</h2>'+map_view(qr)+'</section>')
        out.append('<section class="block"><h2>Quarterly trends | rolling 24 months</h2><div class="table-scroll"><table><thead><tr><th>Calendar quarter</th><th>Regional awards</th><th>Regional award value</th><th>External regional-partner awards</th></tr></thead><tbody>')
        start=qstart(minus_months(day,24))
        while start<=day:
            next_q=minus_months(start,-3)
            s=summary(period_rows(rows,start,date.fromordinal(min(day.toordinal(),next_q.toordinal()-1))))
            label=quarter(start)+(" (partial)" if start==qstart(day) or start<minus_months(day,24) else "")
            out.append(f'<tr><td>{label}</td><td>{s["awards"]}</td><td>{money(s["dollars"])}</td><td>{s["external"]}</td></tr>')
            start=next_q
        out.append('</tbody></table></div></section>')
        out.append('<section class="block"><h2>Award inventory</h2><p>Includes records with an award date inside the rolling window and separately labeled possible in-window fiscal-year-only records. Undated awards are excluded from quarterly metrics.</p>'+award_table(rows,True)+'</section>')
        out.append('<section class="block"><h2>Company and researcher overlay</h2><p>Company identities use UEI, then DUNS, then normalized name/state. Named investigators and institutions come from the award record; independent affiliations and company matches have not yet been verified.</p>'+company_profiles(rows)+'</section>')
        out.append('<section class="block"><h2>Quarter-to-date by agency</h2>'+rollup(qr,"agency","Agency")+'</section>')
    c=state.get("coverage",{})
    out.append('<section class="block"><h2>Sources and methodology</h2><p><a href="'+PORTAL+'">SBIR.gov Award Data</a> · <a href="https://www.sbir.gov/data-resources/data-dictionary/award">Data dictionary</a> · <a href="https://www.dhcd.virginia.gov/region-two">GO Virginia Region 2</a></p><p>Regional recipients use exact Census county geocoding of Virginia awardee addresses. External STTR connections use a conservative named-institution match; an institution name is not proof of a specific campus or research location. External awards are never included in regional recipient dollars.</p>')
    if c: out.append(f'<p>Virginia candidate records: {c["va_candidates"]:,}; exact county matches: {c["va_geocoded"]:,}; unresolved: {c["va_unresolved"]:,}. Unresolved recipients are excluded from regional totals. Conflicting duplicate regional award IDs excluded: {c.get("conflicting_ids",0)}.</p>')
    out.append('<p>The bulk award source is refreshed monthly; the weekly pipeline checks for changes. Award dates reflect reported contract starts, not announcement dates or cash disbursements. USAspending, NIH, NSF, SCC and RBTC/RAMP joins are planned, not collected in this MVP.</p></section>')
    return "".join(out)
