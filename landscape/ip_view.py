"""Render the IP business-development briefing from a reviewed snapshot."""
from collections import Counter
from html import escape
from urllib.parse import urlsplit
def e(v): return escape(str(v),quote=True)
def link(url,label):
    if urlsplit(url).scheme!="https" or not urlsplit(url).hostname: return ""
    return f'<a href="{e(url)}">{e(label)}</a>'
def validate_ip(d):
    for k in ("as_of","cutoff","reviewed_on","projects","patents"):
        if k not in d: raise ValueError("Missing IP field: "+k)
    for rows in (d["projects"],d["patents"]):
        if len({r["id"] for r in rows})!=len(rows): raise ValueError("Duplicate IP evidence")
        for r in rows:
            if not (d["cutoff"]<=r["date"]<=d["as_of"]) or not link(r["url"],"record"): raise ValueError("Invalid IP evidence")
def tile(label,value,note):
    return f'<div class="ip-metric"><span>{e(label)}</span><strong>{e(value)}</strong><small>{e(note)}</small></div>'
def project(r):
    tags="".join(f'<span class="ip-tag">{e(t)}</span>' for t in r["services"])
    desc=r["description"]
    body=f'<p>{e(desc)}</p>' if len(desc)<=300 else f'<p>{e(desc[:280])}…</p><details><summary>Full source description</summary><p>{e(desc)}</p></details>'
    web=link(r.get("website",""),"Company website")
    return f'<article class="ip-project" data-kind="{e(r["kind"])}" data-services="{e("|".join(r["services"]))}"><div class="ip-project-top"><span class="ip-stage">{e(r["stage"])}</span><time>{e(r["date"])}</time></div><h3>{e(r["title"])}</h3><p class="ip-org">{e(r["organization"])} · {e(r["location"])}</p><p class="ip-amount">{e(r["amount"])}</p>{body}<div class="ip-tags" aria-label="Relevant disciplines">{tags}</div><p class="sources">{link(r["url"],r["source"])}{" · "+web if web else ""}</p></article>'
def render_ip(d):
    projects=d["projects"]; patents=d["patents"]
    kinds=Counter(r["kind"] for r in projects)
    grants=sum(r["kind"]=="Granted patent" for r in patents)
    services=sorted({t for r in projects for t in r["services"]})
    options=lambda values:"".join(f'<option value="{e(v)}">{e(v)}</option>' for v in values)
    metrics=tile("Project signals",len(projects),"Captured project evidence, not unique organizations")+tile("Federal award records",kinds["Federal award evidence"]+kinds["SBIR/STTR award"],"Cross-source exact award-ID deduplication")+tile("Research / commercialization signals",len(projects)-kinds["Federal award evidence"]-kinds["SBIR/STTR award"],"Reviewed university announcements")+tile("Patent publications reviewed",len(patents),f"{grants} grants · {len(patents)-grants} applications")
    bulk=d.get("bulk_import")
    bulk_note=(f'<p>Official XML import: {e(bulk["national_documents_scanned"])} document records scanned across {len(bulk["files"])} supplied files; {e(bulk["regional_city_proxy_records"])} city-proxy matches before edition date filtering. Supplied file coverage is not necessarily complete.</p>' if bulk else "")
    geo_types=sorted({r.get("geo_type","Institutional affiliation") for r in patents})
    patent_kinds=sorted({r["kind"] for r in patents})
    rows="".join(f'<tr class="ip-patent-row" data-geo="{e(r.get("geo_type","Institutional affiliation"))}" data-kind="{e(r["kind"])}"><td>{e(r["date"])}</td><td><strong>{e(r["title"])}</strong><br>{link(r["url"],r["id"])}</td><td>{e(r["organization"])}<br><small>{e(r["inventors"])}</small><br><small>{e(r.get("geography","Institutional affiliation"))}</small></td><td>{e(r["kind"])}</td><td>{e(r["sector"])}</td></tr>' for r in patents)
    return f"""
    <link rel="stylesheet" href="/landscape-reports/ip.css?v=2">
    <section class="block ip-overview"><div class="ip-project-top"><h2>Intelligence snapshot</h2><span class="ip-stage">Demo edition · partial coverage</span></div>
    <p>Evidence window: {e(d['cutoff'])} to {e(d['as_of'])}. Counts describe this captured inventory, not total regional activity.</p>
    <div class="ip-metrics">{metrics}</div>
    <p class="ip-note"><strong>What to watch:</strong> Upstream research and commercialization awards are early indicators of technology translation. Patent grants and published applications show later-stage intellectual property activity.</p></section>
    <section class="block" id="ip-opportunities"><details class="ip-section"><summary><h2>Emerging Translation &amp; Commercialization Opportunities</h2><span class="ip-section-count">{len(projects)} signals</span></summary>
    <p>Explore research, development and commercialization activity by project and organization. Relevant professional disciplines are inferred from public developments; they do not establish an unmet need.</p>
    <div class="ip-filters"><label>Search projects<input id="ip-search" type="search" placeholder="Company, technology, project…"></label><label>Signal type<select id="ip-kind"><option value="">All signals</option>{options(sorted(kinds))}</select></label><label>Relevant discipline<select id="ip-service"><option value="">All services</option>{options(services)}</select></label></div>
    <p id="ip-count" role="status">{len(projects)} project signals</p><div class="ip-projects">{''.join(project(r) for r in projects)}</div></details></section>
    <section class="block"><details class="ip-section"><summary><h2>Patent &amp; IP Activity</h2><span class="ip-section-count">{len(patents)} records</span></summary><p>Selected regional corporate, institutional and inventor-linked public documents. Includes out-of-state assignees when a local inventor is listed. Not a geographic census, current legal-status determination or exhaustive patent search.</p>{bulk_note}
    <div class="ip-filters"><label>Search patents<input id="ip-patent-search" type="search" placeholder="Patent, organization, inventor, location…"></label><label>Regional link<select id="ip-patent-geo"><option value="">All geographic links</option>{options(geo_types)}</select></label><label>Event type<select id="ip-patent-kind"><option value="">All events</option>{options(patent_kinds)}</select></label></div><p id="ip-patent-count" role="status">{len(patents)} patent records</p>
    <div class="table-scroll" tabindex="0"><table><thead><tr><th>Publication date</th><th>Technology / document</th><th>Listed organization / inventors</th><th>Event</th><th>Sector</th></tr></thead><tbody>{rows}</tbody></table></div></details></section>
    <section class="block"><details><summary>Sources, coverage and methodology</summary>
    <ul><li>University announcements and selected public patent documents: manually reviewed {e(d['reviewed_on'])}; patent records linked via Google Patents and Justia. Geography is based on listed city/state or institutional affiliation, not current ownership or confirmed workplace. Inventor-linked records can have nonregional assignees; an unlisted applicant is not proof of independent ownership. Verify legal status and ownership independently in USPTO records.</li><li>SBA recorded award dates; snapshot checked {e(d['sbir_checked'])}; exact county and conservative ZIP-proxy matches are labeled. USAspending award start dates and keyword supplement checked {e(d['spending_checked'])}; separate evidence, not a complete funding census. Identical award IDs are suppressed across sources; other overlaps may remain. No dollars are aggregated.</li><li>Automated USPTO bulk/API, PatentsView, trademarks, assignments, NIH RePORTER and NSF feeds have not been connected. A local official XML importer is available; importing selected files does not certify complete coverage. No statewide/national comparisons, first-time-patentee counts or geographic trends are asserted.</li><li>Quarterly editions with weekly updates are the intended cadence, not an active scheduler. No solicitation or confirmed demand is represented.</li></ul></details></section>
    <script src="/landscape-reports/ip.js?v=2" defer></script>"""
