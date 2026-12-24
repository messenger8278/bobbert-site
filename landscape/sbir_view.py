"""Render a persistent SBIR/STTR tracker and immutable weekly digest editions."""
from collections import Counter
from datetime import date
from html import escape
import json
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from sbir_collect import PORTAL, minus_months, week_of, ZCTA_URL
from sbir_spending import award_url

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
                proxy=sum(r.get("region_method")=="zcta_proxy" for r in local),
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
                sbir=dict(checked=state["checked"],last_success=state["last_success"],status=state["status"],coverage=state["coverage"],quarter=q,changes=rows,baseline=state["baseline"],as_of=day.isoformat(),spending=state.get("spending",{}),source_modified=state.get("modified","")))

def validate_sbir(d):
    if d["status"] not in {"not_run","failed","collected","unchanged"}: raise ValueError("Invalid SBIR status")
    if not d["last_success"] and d["quarter"] is not None: raise ValueError("SBIR totals without collection")
    for r in d["changes"]:
        if not r["recipient_region2"] and not r["partner_region2"]: raise ValueError("Non-regional SBIR row")

def metric_notes(q):
    if not q: return ""
    return (f'<p class="sources">{q["missing_amount"]} regional award(s) missing reported amounts.</p>' if q["missing_amount"] else "")+(f'<p class="sources">{q["proxy"]} regional recipient record(s) are ZIP/ZCTA-based estimates, not exact street matches.</p>' if q.get("proxy") else "")

def metrics(q,show_notes=True):
    if q is None: return '<p class="sources">Not yet collected. Totals are unavailable, not zero.</p>'
    return '<div class="sbir-metrics">'+''.join(f'<div><small>{escape(label)}</small><strong>{escape(str(value))}</strong></div>' for label,value in [
        ("Identified regional recipient awards",q["awards"]),("Identified regional companies",q["companies"]),("SBA award value identified",money(q["dollars"])),("Awards linked via regional STTR partner only",q["external"])])+'</div>'+(metric_notes(q) if show_notes else "")

def link(r):
    return PORTAL+"?"+urlencode({"company_name":r["company"]})
def safe_website(value):
    if value and "://" not in value: value="https://"+value
    try:
        return value if urlsplit(value).scheme in {"http","https"} and urlsplit(value).hostname else ""
    except ValueError:
        return ""
def award_table(rows, searchable=False):
    controls=('<div class="archive-filters"><label>Search awards<input id="sbir-search" type="search" placeholder="Company, researcher, agency, technology…"></label><label>Regional connection<select id="sbir-scope"><option value="">All connections</option><option value="recipient">Regional recipient</option><option value="partner">Regional partner only</option></select></label><label>Phase<select id="sbir-phase"><option value="">All phases</option><option>Phase I</option><option>Phase II</option></select></label></div><p id="sbir-count" role="status"></p>' if searchable else "")
    out=[]
    for r in rows:
        scope="recipient" if r["recipient_region2"] else "partner"
        region=("Regional recipient · ZIP/ZCTA estimate" if r.get("region_method")=="zcta_proxy" else "Regional recipient · exact match") if scope=="recipient" else ("Regional recipient not established" if r["state"]=="VA" and r.get("region_method","unresolved")=="unresolved" else "Partner-only recipient")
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

def coverage_notice(c):
    if not c: return '<p class="sources">Geographic coverage unavailable.</p>'
    n=c.get("va_candidates",0); unresolved=c.get("va_unresolved",0)
    return (f'<p class="sbir-coverage"><strong>Coverage: {n-unresolved:,} of {n:,} Virginia candidate records geographically classified.</strong> '
            f'{c.get("va_geocoded",0):,} exact address matches; {c.get("va_zcta_region",0):,} estimated Region 2 and {c.get("va_zcta_outside",0):,} estimated outside Region 2 via ZIP/ZCTA; '
            f'{unresolved:,} unresolved. Identified awards are not complete regional totals. A zero means no record identified in this source, not proof of no awards.</p>')

def lapse_note():
    return ('<p class="sources">Program authority expired September 30, 2025; reauthorization occurred April 13, 2026 through September 30, 2031. '
            'New awards were suspended during the lapse and reporting can lag after restart. '
            '<a href="https://www.govinfo.gov/content/pkg/PLAW-119publ83/html/PLAW-119publ83.htm">Public Law 119-83</a> · '
            '<a href="https://www.everycrsreport.com/reports/R48629.html">Congressional Research Service</a>.</p>')

def spending_description(value):
    """Compact source-text preview, preserving the complete description in a disclosure."""
    full=" ".join((value or "").split())
    if not full:
        return '<span class="sources">Not reported</span>'
    # NSF abstracts commonly begin with a title followed by a broader-impact paragraph.
    # Keep a source-derived title when possible, rather than displaying the full abstract.
    title=re.split(r"\s*[-–—]\s*(?=the broader(?:/commercial)? impact|the broader/commercial impact)",full,maxsplit=1,flags=re.I)[0].strip()
    if len(title)>170:
        cut=title[:167].rsplit(" ",1)[0] or title[:167]
        title=cut+"…"
    if title==full:
        return f'<span class="sbir-spending-title">{escape(full)}</span>'
    return (f'<span class="sbir-spending-title">{escape(title)}</span>'
            '<details class="sbir-award-description"><summary>Full project description</summary>'
            f'<p>{escape(full)}</p></details>')

def spending_table(spending, day=None):
    rows=spending.get("records",[])
    if not rows: return '<p>No independent records available yet.</p>'
    status=spending.get("status","manual")
    note=(f'{len(rows):,} award records · Last API check: '+escape(spending.get("checked","")) if status=="collected" else
          "Latest API check failed; showing retained evidence." if status=="failed" else "Individually checked federal award pages; automated search has not yet run.")
    out=['<p class="sources">'+note+'</p><p class="sources">USAspending obligations are reported separately from SBA award values. Keyword matches may be incomplete or require review.</p>',
         '<div class="table-scroll sbir-spending" tabindex="0" role="region" aria-label="Independent federal award evidence">',
         '<table><colgroup><col class="sbir-spending-date"><col class="sbir-spending-recipient"><col class="sbir-spending-project"><col class="sbir-spending-agency"><col class="sbir-spending-amount"></colgroup>',
         '<thead><tr><th scope="col">Start date</th><th scope="col">Recipient / award ID</th><th scope="col">Project</th><th scope="col">Agency</th><th scope="col">Obligated</th></tr></thead><tbody>']
    for r in rows:
        link=f'<a href="{escape(award_url(r),quote=True)}">{escape(r["award_id"])}</a>'
        provenance='<small class="sbir-spending-provenance">Reviewed award page</small>' if r.get("source")=="Reviewed award page" else ""
        out.append(f'<tr><td class="sbir-spending-date">{escape(r["date"])}</td>'
                   f'<th scope="row" class="sbir-spending-recipient"><strong>{escape(r["company"])}</strong><small class="sbir-spending-id">{link}</small>{provenance}</th>'
                   f'<td class="sbir-spending-project">{spending_description(r.get("description",""))}</td>'
                   f'<td class="sbir-spending-agency">{escape(r["agency"])}</td>'
                   f'<td class="sbir-spending-amount">{money(r["amount_cents"]) if r["amount_cents"] is not None else "Not reported"}</td></tr>')
    return "".join(out)+'</tbody></table></div>'

def supplemental_context(spending,day,show_notes=True):
    rows=spending.get("records",[])
    if not rows: return ""
    current=sum(qstart(day).isoformat()<=r["date"]<=day.isoformat() for r in rows)
    year=sum(r["date"].startswith(str(day.year)) for r in rows)
    return f'<p><strong>Independent USAspending evidence:</strong> {year} identified {day.year} award starts; {current} in the current calendar quarter.'+(" These records are reported separately below and are not included in SBA totals." if show_notes else "")+"</p>"

def toggle(title,body):
    return '<details class="block sbir-section"><summary>'+escape(title)+'</summary>'+body+'</details>'

def render_digest(d):
    out=['<link rel="stylesheet" href="/landscape-reports/sbir.css?v=6">',f'<p class="sources">Reporting week beginning {week_of(date.fromisoformat(d["as_of"]))} · edition as of {escape(d["as_of"])}</p>',f'<p><a href="{TRACKER}">Open SBIR | STTR Tracker →</a></p>']
    q=d["quarter"]
    out.append('<section class="block"><h2>Regional activity'+(" | "+escape(q["label"]) if q else "")+'</h2>'+metrics(q)+coverage_notice(d.get("coverage",{}))+supplemental_context(d.get("spending",{}),date.fromisoformat(d["as_of"]))+lapse_note()+'</section>')
    out.append('<details class="block sbir-section"><summary>New and changed awards</summary>')
    if d["status"] in {"failed","not_run"}: out.append('<p>Weekly changes cannot be verified until collection succeeds.</p>')
    elif d["baseline"]: out.append('<p>Baseline edition; see the tracker for the complete inventory.</p>')
    elif not d["changes"]: out.append('<p>No new or changed records were found in the checked source this week.</p>')
    else: out.append(award_table(d["changes"]))
    out.append('</details>')
    spending=d.get("spending",{})
    if spending.get("records"):
        if spending.get("status")=="manual": shown=spending["records"]
        else: shown=[r for r in spending["records"] if r["id"] in spending.get("new_ids",[])]
        body=spending_table(dict(spending,records=shown)) if shown else '<p>No newly identified USAspending records in this edition. See the tracker for the complete separate evidence inventory and source status.</p>'
        out.append(toggle("Independent federal award evidence (USAspending)",body))
    out.append('<details class="block sbir-section"><summary>Member plays and regional follow-up</summary><h3>What Is RBIA/RBTC Doing</h3><p>Use the tracker to identify potential commercialization support and follow up with relevant awardees. No specific staff outreach is asserted.</p><h2>RBIA/RBTC Member Plays</h2><p>Explore award recipients, research partners and relevant technologies for potential collaboration, supplier relationships or commercialization support.</p></details>')
    out.append('<p class="sources">Source: <a href="'+PORTAL+'">SBA SBIR/STTR award database</a>. Reporting may lag; award value is not cash received. External collaborator awards are not counted as regional award dollars.</p>')
    return "".join(out)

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

def quarterly_series(rows,day,coverage):
    """Newest first; count the same dated SBA source window shown in the tracker."""
    start=qstart(minus_months(day,24))
    periods=[]
    counts=coverage.get("source_period_counts")
    while start<=day:
        next_q=minus_months(start,-3)
        end=date.fromordinal(min(day.toordinal(),next_q.toordinal()-1))
        totals=summary(period_rows(rows,start,end))
        k=quarter(start)
        label=k+(" (partial)" if start==qstart(day) or start<minus_months(day,24) else "")
        raw=counts.get(k,{"virginia":0,"national":0}) if counts is not None else {}
        periods.append(dict(label=label,totals=totals,virginia=raw.get("virginia"),national=raw.get("national")))
        start=next_q
    return list(reversed(periods))

def national_comparison(periods):
    def count(value): return "—" if value is None else f"{value:,}"
    out=['<h3>How does VA Region 2 stack up nationally?</h3><div class="sbir-quarter-grid" role="group" aria-label="Quarterly SBA award record comparison">']
    for p in periods:
        out.append(f'<div class="sbir-quarter-card"><h4>{escape(p["label"])}</h4><dl class="sbir-quarter-values">')
        for label,value in (("Region 2 awards",p["totals"]["awards"]),("Virginia source records",p["virginia"]),("Nationwide source records",p["national"])):
            out.append(f'<div><dt>{label}</dt><dd>{count(value)}</dd></div>')
        out.append('</dl></div>')
    return "".join(out)+'</div>'


def render_tracker(state, latest_slug):
    out=['<link rel="stylesheet" href="/landscape-reports/sbir.css?v=6"><h1>SBIR | STTR Tracker</h1><p class="intro">Federal small-business research awards and regional research partnerships. Quarterly focus, rolling 24-month inventory.</p><p class="sbir-lapse">New awards under the SBIR / STTR grant programs were suspended from October 1, 2025, through April 12, 2026. Reporting data will be limited during this period. Existing awards continued; the programs were reauthorized April 13, 2026.</p>']
    if latest_slug: out.append(f'<p><a href="/landscape-reports/{escape(latest_slug)}/">Latest weekly digest →</a></p>')
    c=state.get("coverage",{})
    if not state["last_success"]:
        out.append('<section class="block"><h2>Regional activity</h2><p>No verified SBA records or totals are available yet.</p>'+supplemental_context(state.get("spending",{}),date.fromisoformat(state["as_of"]),False)+'</section>')
    else:
        day=date.fromisoformat(state["last_success"])
        if state["status"]=="failed": out.append('<p class="best-move">Latest collection failed; displaying last verified snapshot.</p>')
        rows=state["rows"]; qr=period_rows(rows,qstart(day),day)
        dated=[r for r in rows if r["date"]]
        out.append(f'<p class="sources">Last successful SBA source check: {day.isoformat()}. Dated award inventory: {minus_months(day,24)} through {day}.</p>')
        periods=quarterly_series(rows,day,c)
        q=summary(qr); trailing=summary(dated)
        activity=(f'<section class="block"><h2>Regional activity</h2><h3>Quarter-to-date | {quarter(day)}</h3>'+metrics(q,False))
        if not q["awards"]:
            activity+='<p>No new regional awards identified quarter to date in the SBA dataset.</p>'
        activity+='<h3>Trailing 24 months | identified records with dates</h3>'+metrics(trailing,False)+supplemental_context(state.get("spending",{}),day,False)+national_comparison(periods)+'</section>'
        out.append(activity)
        trend=['<div class="table-scroll"><table><thead><tr><th>Calendar quarter</th><th>Identified regional awards</th><th>SBA award value</th><th>Partner-only awards</th></tr></thead><tbody>']
        for period in periods:
            s=period["totals"]
            trend.append(f'<tr><th scope="row">{escape(period["label"])}</th><td>{s["awards"]}</td><td>{money(s["dollars"])}</td><td>{s["external"]}</td></tr>')
        trend.append('</tbody></table></div>')
        out.append(toggle("Quarterly trends | rolling 24 months","".join(trend)))
        out.append(toggle("Award inventory",'<p>Includes records with an award date inside the rolling window and separately labeled possible in-window fiscal-year-only records. Undated awards are excluded from quarterly metrics.</p>'+award_table(rows,True)))
        out.append(toggle("Company and researcher overlay",'<p>Company identities use UEI, then DUNS, then normalized name/state. Named investigators and institutions come from the award record; independent affiliations and company matches have not yet been verified.</p>'+company_profiles(rows)))
        out.append(toggle("Quarter-to-date by agency",rollup(qr,"agency","Agency")))
    if state.get("spending",{}).get("records"):
        out.append(toggle("Independent federal award evidence | USAspending",spending_table(state["spending"])))
    methodology=['<p><a href="'+PORTAL+'">SBIR.gov Award Data</a> · <a href="https://www.sbir.gov/data-resources/data-dictionary/award">Data dictionary</a> · <a href="https://www.dhcd.virginia.gov/region-two">GO Virginia Region 2</a> · <a href="'+ZCTA_URL+'">Census ZCTA–county relationship file</a></p>',
                 '<p>Regional recipients use exact Census county geocoding of Virginia awardee addresses, supplemented by a conservative ZIP/ZCTA proxy only when all intersecting land counties are in Region 2 (or all outside it). ZIPs crossing the boundary remain unresolved. ZCTA geography is an approximation, not a postal-address confirmation. STTR connections use a named-institution match; institutional name is not proof of a campus or research location. Partner-only award values are not regional recipient dollars.</p>']
    methodology.append(coverage_notice(c))
    if state["last_success"]:
        notes=metric_notes(trailing)
        if notes: methodology.append('<p>Trailing 24-month data notes:</p>'+notes)
    methodology.append('<p>National comparison: Virginia and nationwide values count dated SBA source rows before geographic matching or deduplication. Region 2 counts are deduplicated identified regional recipient awards. Partial quarters are shown for the current quarter and the oldest portion of the rolling 24-month window. Zero denotes no records identified in the collected source, not proof no awards were issued. Unavailable source counts are shown as a dash. USAspending project starts and obligated amounts are reported separately and not included in SBA totals.</p>')
    methodology.append(lapse_note())
    methodology.append('<p>Bulk SBA files refresh monthly; weekly checks discover changes. Award dates reflect reported contract starts. USAspending is an independent keyword-based cross-check, not a merged total. NIH, NSF, SCC and RBTC/RAMP joins remain planned.</p>')
    out.append(toggle("Sources and methodology","".join(methodology)))
    return "".join(out)
