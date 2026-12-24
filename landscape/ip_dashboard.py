"""IP dashboard and source-linked engagement recommendations."""
from html import escape
from ip_analysis import summarize,engagement,profile

def e(x): return escape(str(x),quote=True)
def tile(label,value,note): return f'<div class="ip-metric"><span>{e(label)}</span><strong>{e(value)}</strong><small>{e(note)}</small></div>'
def safe_link(url,txt):
    if url.startswith("https://") or url.startswith("/landscape-reports/"): return f'<a href="{e(url)}">{e(txt)}</a>'
    return e(txt)
def trend_chart(trend):
    if not trend: return '<p>No dated patent records available.</p>'
    # Draw paired series on a shared scale. Periods with no data are omitted, not zero-filled.
    peak=max(1,max(max(r["grants"],r["applications"]) for r in trend)); n=len(trend); width=max(560,n*65); h=220
    x=lambda i: 48+((width-78)*i/max(1,n-1)) if n>1 else width/2
    y=lambda v: 172-v/peak*139
    grid="".join(f'<line x1="37" y1="{y(v):.1f}" x2="{width-18}" y2="{y(v):.1f}" stroke="var(--line)"/><text x="29" y="{y(v)+4:.1f}" text-anchor="end" fill="var(--muted)" font-size="11">{v}</text>' for v in sorted({0,peak//2,peak}))
    def series(key,color):
        return "".join(f'<circle cx="{x(i):.1f}" cy="{y(r[key]):.1f}" r="4" fill="{color}"><title>{e(r["period"])}: {r[key]}</title></circle>' for i,r in enumerate(trend)) + (f'<polyline points="{" ".join(f"{x(i):.1f},{y(r[key]):.1f}" for i,r in enumerate(trend))}" stroke="{color}" stroke-width="2.4" fill="none"/>' if n>1 else "")
    labels="".join(f'<text x="{x(i):.1f}" y="196" text-anchor="middle" fill="var(--muted)" font-size="11">{e(r["period"])}</text>' for i,r in enumerate(trend))
    rows="".join(f'<tr><th>{e(r["period"])}</th><td>{r["grants"]}</td><td>{r["applications"]}</td></tr>' for r in trend)
    return f'<div class="ip-chart-legend"><span>● Grants</span><span>● Published applications</span></div><div class="ip-chart-scroll"><svg viewBox="0 0 {width} {h}" role="img" aria-label="Captured patent activity by quarter; values also available in table">{grid}{series("grants","#328d74")}{series("applications","#5e92d0")}{labels}</svg></div><details><summary>Chart data</summary><div class="table-scroll"><table><thead><tr><th>Quarter</th><th>Grants</th><th>Published applications</th></tr></thead><tbody>{rows}</tbody></table></div></details>'
def dashboard(d):
    a=d.get("analytics") or summarize(d)
    count_note="Captured records · quarter to date"
    items=[("Granted patents",a["grants"],count_note),("Published applications",a["applications"],count_note),("Research award signals",a["research"],count_note),("Commercialization signals",a["commercialization"],"Award / program / translation events, QTD"),("Organizations represented",a["organizations"],"Distinct observed names, QTD"),("Project signals",a["signals"],count_note)]
    bench=d.get("bulk_import",{}).get("patentsview",{}).get("coverage",[])
    comparisons=""
    if bench:
        cells=[]
        for b in bench:
            for q,v in sorted(b["quarters"].items(),reverse=True):
                if q not in {a["quarter"],max(b["quarters"])}: continue
                cells.append(f'<tr><td>{e(q)}</td><td>{e(b["kind"])}</td><td>{v.get("region2",0)}</td><td>{v.get("virginia",0)}</td><td>{v.get("national",0)}</td></tr>')
        if cells: comparisons='<h3>PatentsView comparison · available period</h3><p>Official table records; county-FIPS region and any VA inventor/assignee geography. Partial releases and applicant-only omissions may affect totals.</p><div class="table-scroll"><table><thead><tr><th>Period</th><th>Event</th><th>Region 2</th><th>Virginia</th><th>US documents</th></tr></thead><tbody>'+"".join(cells)+'</tbody></table></div>'
    else: comparisons='<p class="sources">State and national comparisons: not yet available from a validated official historical import.</p>'
    return f'<section class="block ip-overview"><div class="ip-project-top"><h2>Regional activity | {e(a["quarter"])}</h2><span class="ip-stage">Quarter to date · partial coverage</span></div><p>Through {e(d["as_of"])}. These are counts of captured public records, not estimates of total regional activity. Research award totals and changes await validated coverage.</p><div class="ip-metrics">{"".join(tile(*x) for x in items)}</div><h3>Patent activity by quarter</h3><p class="sources">Observed records only. An absent quarter is not plotted; zero in a plotted quarter means no record captured in that category. Historical totals and YoY growth are unavailable until validated.</p>{trend_chart(a["trend"])}{comparisons}</section>'
def recommendations(d):
    records=d.get("engagement") or engagement(d)
    if not records: return ""
    def cards(key):
        return "".join(f'<div class="ip-engage-item"><strong>{e(r["name"])}</strong><p class="sources">{e(r["title"])} · {e(r["date"])} · {safe_link(r["url"],"Source")}</p><p>{e(r[key])}</p></div>' for r in records)
    return '<section class="block ip-engage"><h2>Suggestions for engagement</h2><p class="ip-note"><strong>Executive recommendation:</strong> Convene a targeted commercialization resource discussion around the most recent public projects. Verify readiness and existing support first; offer voluntary connections to relevant ecosystem resources rather than assuming a need or commitment.</p><details class="ip-section"><summary><h3>Ecosystem partners</h3></summary>'+cards("ecosystem")+'</details><details class="ip-section"><summary><h3>General business recommendations</h3></summary>'+cards("business")+'</details><details class="ip-section"><summary><h3>Legal Professionals</h3></summary><p>Educational and relationship-development suggestions only. Public signals do not establish unmet legal needs or representation status; verify relevant professional obligations, conflicts and consent before engaging.</p>'+cards("legal")+'</details></section>'
def organizations(d):
    groups=d.get("profiles") or profile(d)
    if not groups:return ""
    cards="".join(f'<div class="ip-engage-item"><strong>{e(g["organization"])}</strong><ul>{"".join(f"<li>{e(r['date'])} · {e(r['kind'])} · {safe_link(r['url'],r['title'])}</li>" for r in g["events"][:10])}</ul></div>' for g in groups)
    return '<section class="block"><details class="ip-section"><summary><h2>Organizations with multiple observed signals</h2><span class="ip-section-count">'+str(len(groups))+' organizations</span></summary><p>Exact normalized organization-name matches only; not verified corporate identity. Similar names remain separate unless confirmed. Records can be from different dates and sources; matching does not prove a shared project.</p>'+cards+'</details></section>'
