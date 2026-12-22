"""Compact executive-facing dashboard for expanded frozen issue schema."""
from datetime import date
from executive_view import esc, link, count_list


def source(slug):
    return link(slug, "Source briefing")


def sources(slugs):
    return " · ".join(link(slug, slug.replace("-legislative", " · policy").replace("-qcew", " · employment growth").replace("-employment", " · job postings").replace("-events", " · events")) for slug in slugs)


def month(value):
    return date.fromisoformat(value + "-01").strftime("%B %Y")


def chart(rows):
    if not rows:
        return ""
    vals = [(r["month"], 100 * (r["jobs"] - r["prior_jobs"]) / r["prior_jobs"]) for r in rows]
    bound = max(0.1, max(abs(v) for _, v in vals))
    bars = []
    for m,v in vals:
        width = abs(v) / bound * 50
        left = 50 if v >= 0 else 50-width
        bars.append(f'<div class="exec-chart-row"><span>{esc(month(m))}</span>'
                    f'<div class="exec-chart-track" aria-hidden="true"><div class="exec-chart-zero"></div>'
                    f'<div class="exec-chart-bar {"negative" if v < 0 else ""}" style="left:{left:.2f}%;width:{width:.2f}%"></div></div>'
                    f'<strong>{v:+.2f}%</strong></div>')
    return '<figure class="exec-chart"><figcaption>Regional covered employment · year-over-year change</figcaption>' + "".join(bars) + '<p class="sources">Zero is the center line. Negative values extend left; positive values extend right.</p></figure>'


def metric(value, label, detail):
    return f'<div><strong>{esc(value)}</strong><span>{esc(label)}</span><small>{esc(detail)}</small></div>'


def render_dashboard(d):
    f,e,s,n,q,p,v = (d.get(k) for k in ("formations","employment","startup","funding","qcew","policy","events"))
    qlast = q["monthly"][-1] if q and q["monthly"] else None
    out = ['<link rel="stylesheet" href="/landscape-reports/employment.css?v=1">',
           '<link rel="stylesheet" href="/landscape-reports/executive.css?v=1">',
           f'<p class="exec-period"><strong>{esc(month(d["month"]))}</strong> · through {esc(d["through"])}'
           + (' · Month-to-date' if d["partial_month"] else '') + ' · Refreshed weekly</p>',
           '<section class="block"><h2>Executive Summary</h2>']
    if d["highlights"]:
        out.append('<ul class="exec-takeaways">' + "".join(f'<li>{esc(h["text"])} <span class="sources">({source(h["slug"])})</span></li>' for h in d["highlights"]) + '</ul>')
    else:
        out.append('<p>Statistical rollup prepared from source reports; editorial takeaways have not yet been added.</p>')
    c = d["changes"]
    out.append('</section><section class="block"><h2>Changes Since Last Briefing</h2>')
    if c["previous"]:
        out.append(f'<p>Compared with {link(c["previous"], "the preceding executive edition")}.</p>')
    out.append('<ul>' + "".join(f'<li>{esc(t)}</li>' for t in c["notes"]) + '</ul></section>')
    out.append('<section class="block"><h2>Regional Economic Dashboard</h2><div class="employment-metrics exec-metrics">')
    out.append(metric(f'{qlast["jobs"]:,}' if qlast else "—", "Regional covered employment",
               f'{(qlast["jobs"]/qlast["prior_jobs"]-1):+.2%} year over year · {month(qlast["month"])}' if qlast else "No monthly QCEW observation"))
    out.append(metric(f'{f["count"]:,}' if f else "—", "Business registrations",
               f'{f["days"]} of {f["expected_days"]} elapsed days covered' if f else "No formation report"))
    out.append(metric(f'{e["count"]:,}' if e else "—", "Observed job postings",
               f'{e["date"]} · {e["collected"]}/{e["registered"]} sources' if e else "No posting snapshot"))
    out.append(metric(f'{e["employers"]:,}' if e else "—", "Reported employer names",
               f'Same {e["date"]} snapshot' if e else "No posting snapshot"))
    out.append('</div><h3>Actual employment · BLS QCEW</h3>')
    if qlast:
        out.append(f'<p>{(qlast["jobs"]-qlast["prior_jobs"]):+,} covered jobs year over year. Latest observation: {esc(month(qlast["month"]))}; source report checked {esc(q["checked"])} ({esc(q["status"])}). These are workplace jobs, not hires or vacancies. {source(q["slug"])}</p>')
        out.append(chart(q["monthly"]))
        if q["insights"]:
            out.append('<ul>' + "".join(f'<li>{esc(i)}</li>' for i in q["insights"][:3]) + '</ul>')
    elif q:
        out.append(f'<p>Monthly observations unavailable in latest QCEW source. {source(q["slug"])}</p>')
    else:
        out.append('<p>No QCEW report available.</p>')
    out.append('<h3>Business formation · reported activity</h3>')
    if f:
        out.append(f'<p>{f["count"]:,} registrations over {f["days"]} covered days; registrations are not confirmed business openings. Uncovered days are unknown, not zero.</p><div class="employment-summary"><div><h4>Reported periods</h4><ul>'
                   + "".join(f'<li>{link(r["slug"],r["start"]+" – "+r["end"])}: <strong>{r["count"]:,}</strong></li>' for r in f["periods"])
                   + '</ul></div><div><h4>Leading localities</h4>' + count_list(f["top_localities"]) + '</div></div>')
    else:
        out.append('<p>No formation coverage for this month.</p>')
    out.append('<h3>Employer demand · advertised opportunities</h3>')
    if e:
        out.append(f'<p>Latest observed snapshot: {link(e["slug"],e["date"])}. Advertisements from {e["collected"]} of {e["registered"]} registered sources are a partial signal of demand, not a vacancy total or hiring measure. Snapshots are not summed.</p>'
                   '<div class="employment-summary"><div><h4>Leading reported areas</h4>' + count_list(e["top_localities"])
                   + '</div><div><h4>Leading reported employers</h4>' + count_list(e["top_employers"]) + '</div></div>')
    else:
        out.append('<p>No posting snapshot for this month.</p>')
    out.append('</section><section class="block"><h2>Innovation &amp; Commercialization</h2>')
    if s:
        out.append(f'<p>{len(s)} distinct developments reported this month. Selected developments and implications appear in the executive summary; the inventory below links to the underlying analysis. Dates are as reported, not independently rechecked.</p><ul>'
                   + "".join(f'<li>{link(i["slug"],i["title"])}' + (f' — {esc(i["timing"])}' if i["timing"] else '') + '</li>' for i in s) + '</ul>')
    else:
        out.append('<p>No published startup developments in this reporting month.</p>')
    out.append('</section><section class="block"><h2>Funding &amp; Investment Opportunities</h2>')
    if n:
        out.append(f'<p>{len(n["current"])} current opportunities and {len(n["watch"])} watchlist entries in the {link(n["slug"],n["date"])} tracker. These are not awards; national pools and regional funds are not added together.</p>')
        for item in d.get("funding_focus", []):
            out.append(f'<div class="exec-focus"><strong>{esc(item["title"])}</strong><p>{esc(item["text"])} <span class="sources">({source(item["slug"])})</span></p></div>')
        out.append('<div class="employment-summary"><div><h3>Current tracker</h3><ul>'
                   + "".join(f'<li>{esc(i["title"])} — {esc(i["timing"])}</li>' for i in n["current"])
                   + '</ul></div><div><h3>Watchlist</h3><ul>'
                   + "".join(f'<li>{esc(i["title"])} — {esc(i["timing"])}</li>' for i in n["watch"]) + '</ul></div></div>')
    else:
        out.append('<p>No published NOFO report for this month.</p>')
    out.append('</section><section class="block"><h2>Legislative &amp; Policy Intelligence</h2>')
    if p:
        out.append(f'<p><strong>{esc(p["headline"])}</strong> · {link(p["slug"],p["issue_date"])}. {esc(p["summary"])}</p><p class="sources">Source report is a dated policy snapshot, not independently verified here. Proposed amounts are not enacted appropriations or open grants.</p><div class="exec-policy">')
        for i in p["items"][:5]:
            out.append(f'<div class="exec-focus"><h3>{esc(i["title"])}</h3><p>{esc(i["summary"])}</p><p class="sources">{esc(i["status"])} {esc(i["implication"])}</p></div>')
        out.append('</div>')
        if p["dates"]:
            out.append('<h3>Key dates in the source report</h3><ul>' + "".join(f'<li>{esc(i["date"])} — {esc(i["event"])}</li>' for i in p["dates"][:4]) + '</ul>')
    else:
        out.append('<p>No legislative briefing available as of publication.</p>')
    out.append('</section><section class="block"><h2>Ecosystem Engagement</h2>')
    if v:
        out.append(f'<p>Six-week planning horizon: {esc(v["start"])} to {esc(v["through"])}. Latest {link(v["slug"],"Event Tracking")} source: {esc(v["issue_date"])}. Calendar coverage: {esc(v["coverage"])}. Public listings only; inclusion does not confirm staff attendance or support.</p>')
        focus = {i["id"]:i["text"] for i in d.get("event_focus",[])}
        items = [i for i in v["items"] if i["id"] in focus] if focus else v["items"][:4]
        if items:
            for i in items:
                out.append(f'<div class="exec-focus"><h3>{esc(i["date"])} · <a href="{esc(i["source"])}">{esc(i["title"])}</a></h3><p>{esc(focus.get(i["id"], "Review event details and relevance to regional priorities."))}</p></div>')
        else:
            out.append('<p>No published calendar listings within this outlook from the available source; this does not imply no regional events.</p>')
    else:
        out.append('<p>No Event Tracking source available.</p>')
    out.append('</section><section class="block"><h2>Strategic Outlook &amp; Executive Actions</h2><p>Suggested leadership considerations, not confirmed RBIA/RBTC commitments.</p>')
    if d["actions"]:
        out.append('<div class="table-scroll" role="region" aria-label="Executive actions" tabindex="0"><table><thead><tr><th>Strategic area</th><th>Signals</th><th>Potential action</th></tr></thead><tbody>')
        for a in d["actions"]:
            out.append(f'<tr><th scope="row">{esc(a["area"])}</th><td>{esc(a["signals"])}<p class="sources">{sources(a["slugs"])}</p></td><td>{esc(a["action"])}</td></tr>')
        out.append('</tbody></table></div>')
    else:
        out.append('<p>Editorial action recommendations pending review.</p>')
    out.append('</section><section class="block"><h2>Source Reports &amp; Data Coverage</h2><p>Each indicator has its own observation or publication period. The executive edition is frozen at preparation; source reports may subsequently be corrected.</p><ul>'
               + "".join(f'<li>{link(r["slug"],r["title"])} · {esc(r["date"])}</li>' for r in sorted(d["sources"],key=lambda r:(r["date"],r["slug"]),reverse=True))
               + '</ul><p class="sources">Missing coverage is not zero activity. Policy details remain subject to the source report’s eligibility and status. Only approved calendar listings are included; raw staff discussion is not reproduced.</p></section>')
    return "".join(out)
