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
    return f'<article class="ip-project" data-kind="{e(r["kind"])}" data-services="{e("|".join(r["services"]))}"><div class="ip-project-top"><span class="ip-stage">{e(r["stage"])}</span><time>{e(r["date"])}</time></div><h3>{e(r["title"])}</h3><p class="ip-org">{e(r["organization"])} · {e(r["location"])}</p><p class="ip-amount">{e(r["amount"])}</p>{body}<div class="ip-tags" aria-label="Potential service categories">{tags}</div><p class="sources">{link(r["url"],r["source"])}{" · "+web if web else ""}</p></article>'
def render_ip(d):
    projects=d["projects"]; patents=d["patents"]
    kinds=Counter(r["kind"] for r in projects)
    grants=sum(r["kind"]=="Granted patent" for r in patents)
    services=sorted({t for r in projects for t in r["services"]})
    options=lambda values:"".join(f'<option value="{e(v)}">{e(v)}</option>' for v in values)
    metrics=tile("Project signals",len(projects),"Captured evidence, not unique clients")+tile("Federal award records",kinds["Federal award evidence"]+kinds["SBIR/STTR award"],"Cross-source exact award-ID deduplication")+tile("Research / commercialization signals",len(projects)-kinds["Federal award evidence"]-kinds["SBIR/STTR award"],"Reviewed university announcements")+tile("Patent publications reviewed",len(patents),f"{grants} grants · {len(patents)-grants} applications")
    rows="".join(f'<tr><td>{e(r["date"])}</td><td><strong>{e(r["title"])}</strong><br>{link(r["url"],r["id"])}</td><td>{e(r["organization"])}<br><small>{e(r["inventors"])}</small></td><td>{e(r["kind"])}</td><td>{e(r["sector"])}</td></tr>' for r in patents)
    return f"""
    <link rel="stylesheet" href="/landscape-reports/ip.css?v=1">
    <section class="block ip-overview"><div class="ip-project-top"><h2>Intelligence snapshot</h2><span class="ip-stage">Demo edition · partial coverage</span></div>
    <p>Evidence window: {e(d['cutoff'])} to {e(d['as_of'])}. Counts describe this captured inventory, not total regional activity.</p>
    <div class="ip-metrics">{metrics}</div>
    <p class="ip-note"><strong>What to watch:</strong> prioritize upstream research and commercialization events for relationship development. Published patent applications and grants are later-stage signals, not evidence that an organization is seeking counsel.</p></section>
    <section class="block" id="ip-opportunities"><h2>Emerging Client &amp; Project Opportunities</h2>
    <p>Explore observed developments by project, organization and potential legal service category. Categories are inferred from the public event; no need for counsel, representation status or availability of work is confirmed.</p>
    <div class="ip-filters"><label>Search projects<input id="ip-search" type="search" placeholder="Company, technology, project…"></label><label>Signal type<select id="ip-kind"><option value="">All signals</option>{options(sorted(kinds))}</select></label><label>Potential legal service<select id="ip-service"><option value="">All services</option>{options(services)}</select></label></div>
    <p id="ip-count" role="status">{len(projects)} project signals</p><div class="ip-projects">{''.join(project(r) for r in projects)}</div></section>
    <section class="block"><h2>Patent &amp; IP Activity</h2><p>Selected Virginia Tech-affiliated public documents reviewed for this demo. Not a geographic census, current legal-status determination or exhaustive patent search.</p>
    <div class="table-scroll" tabindex="0"><table><thead><tr><th>Publication date</th><th>Technology / document</th><th>Listed organization / inventors</th><th>Event</th><th>Sector</th></tr></thead><tbody>{rows}</tbody></table></div></section>
    <section class="block"><details><summary>Sources, coverage and methodology</summary>
    <ul><li>University announcements and selected public patent documents: manually reviewed {e(d['reviewed_on'])}; patent data linked via Google Patents. Verify legal status and ownership independently in USPTO records.</li><li>SBA recorded award dates; snapshot checked {e(d['sbir_checked'])}; exact county and conservative ZIP-proxy matches are labeled. USAspending award start dates and keyword supplement checked {e(d['spending_checked'])}; separate evidence, not a complete funding census. Identical award IDs are suppressed across sources; other overlaps may remain. No dollars are aggregated.</li><li>USPTO bulk/API, PatentsView, trademarks, assignments, NIH RePORTER and NSF feeds have not been connected. No statewide/national comparisons, first-time-patentee counts or geographic trends are asserted.</li><li>Weekly publication is a design goal, not an active scheduler. No solicitation or confirmed demand is represented.</li></ul></details></section>
    <script src="/landscape-reports/ip.js?v=1" defer></script>"""
