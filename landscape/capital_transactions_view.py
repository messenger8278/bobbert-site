"""Investor Digest offering tables and locality choropleth."""
from html import escape
import json
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit
import re
from qcew_monthly import FIPS
from capital.labels import display_quarters

E=lambda v: escape(str(v),quote=True)
def money(v):
    return "—" if v is None else f"${v:,}"

def validate_transactions(t):
    if t["limit"]!=100:
        raise ValueError("Expected top 100 transaction limit")
    if not re.fullmatch(r"\d{4}Q[1-4]",t["quarter"] or ""): raise ValueError("Missing ranking quarter")
    for k in ("va_eligible","region_eligible","unresolved_amendments","ambiguous_chains","unknown_prior","no_positive_change"):
        if type(t[k]) is not int or t[k]<0: raise ValueError("Invalid transaction coverage")
    for key in ("va","region"):
        rows=t[key]
        if len(rows)!=min(t["limit"],t[key+"_eligible"]) or len({r["url"] for r in rows})!=len(rows):
            raise ValueError("Incorrect ranking coverage")
        if [r["quarter_increase"] for r in rows]!=sorted((r["quarter_increase"] for r in rows),reverse=True):
            raise ValueError("Unsorted offering ranking")
        for r in rows:
            if type(r["sold"]) is not int or r["sold"]<=0 or (r["offered"] is not None and (type(r["offered"]) is not int or r["offered"]<0)):
                raise ValueError("Invalid offering amount")
            if type(r["quarter_increase"]) is not int or r["quarter_increase"]<=0 or type(r["prior_sold"]) is not int or r["prior_sold"]<0 or r["sold"]-r["prior_sold"]!=r["quarter_increase"]:
                raise ValueError("Invalid quarterly reported sales increase")
            filed=date.fromisoformat(r["filed"])
            if f"{filed.year}Q{(filed.month-1)//3+1}"!=t["quarter"]: raise ValueError("Transaction outside edition quarter")
            if key=="region" and r["county"] not in FIPS: raise ValueError("Invalid Region 2 ranking geography")
            if not r["issuer"].strip() or r["form"] not in {"D","D/A"}: raise ValueError("Invalid offering")
            if date.fromisoformat(r["initial_date"])>date.fromisoformat(r["filed"]): raise ValueError("Invalid amendment dates")
            link=urlsplit(r["url"])
            if link.scheme!="https" or link.netloc!="www.sec.gov" or not re.fullmatch(r"/Archives/edgar/data/\d+/\d{18}/\d{10}-\d{2}-\d{6}-index\.htm",link.path):
                raise ValueError("Invalid SEC link")
            if set(r)!={"issuer","sector","city","county","initial_date","filed","sold","quarter_increase","prior_sold","offered","form","securities","investors","url"}:
                raise ValueError("Unexpected transaction public fields")
            if not isinstance(r["securities"],list) or (r["investors"] is not None and (type(r["investors"]) is not int or r["investors"]<0)): raise ValueError("Invalid offering terms")

def rank_table(rows,region):
    if not rows: return '<p>No qualifying positive reported securities-sales changes identified in the covered quarter. This does not establish that no investments occurred.</p>'
    body=[]
    for n,r in enumerate(rows,1):
        locality=FIPS[r["county"]] if region else r["city"]
        body.append(f'<tr><td>{n}</td><th scope="row"><a href="{E(r["url"])}">{E(r["issuer"])}</a></th>'
          f'<td>{E(locality or "Not reported")}</td><td>{E(r["sector"])}</td><td>{money(r["quarter_increase"])}</td><td>{money(r["sold"])}</td><td>{money(r["offered"])}</td>'
          f'<td>{E(", ".join(r["securities"]) or "Not specified")}</td>'
          f'<td>{E(r["filed"])}<small class="capital-filing-type">{E("Amended notice" if r["form"]=="D/A" else "Initial notice")}</small></td>'
          f'<td>{r["investors"] if r["investors"] is not None else "—"}</td></tr>')
    return ('<div class="table-scroll capital-rank-table" tabindex="0" role="region" aria-label="Ranked reported securities sales"><table><thead><tr>'
        '<th>Rank</th><th>Issuer / SEC filing</th><th>Locality</th><th>Industry</th><th>Newly reported sold in quarter</th><th>Cumulative reported sold</th><th>Offering amount</th><th>Security type</th><th>Latest filing</th><th>Reported investors</th></tr></thead><tbody>'
        +"".join(body)+'</tbody></table></div>')

def render_transactions(t,quarter_data):
    validate_transactions(t)
    return ('<section class="block"><details class="capital-transactions" open><summary>Significant Capital Transactions</summary>'
        f'<p><strong>Coverage: {E(display_quarters(t["quarter"]))} only.</strong> Ranked by the positive change in reported securities sold during the edition quarter: the latest in-quarter filing minus the most recent pre-quarter filing (or zero for a new offering). These are reported changes, not cash received during the quarter or independently verified closing amounts. '
        'Includes specified issuers outside identified pooled funds and real estate; these are not necessarily venture deals. '
        'Amounts and investors are self-reported. An issuer can appear more than once for separate offerings. Click an issuer to inspect its SEC filing.</p>'
        f'<details class="capital-transaction-list" open><summary>Region 2 | {len(t["region"])} of {t["region_eligible"]} eligible offerings</summary>'
        '<p>Exact locality match on the latest filing. Unresolved addresses are not included in this regional ranking. '
        f'{quarter_data["region"]["filings"]} matched filing records in the quarter, including {quarter_data["region"]["notices"]} initial notices and {quarter_data["region"]["amendments"]} amendments across all issuer categories.</p>'
        +rank_table(t["region"],True)+'</details>'
        f'<details class="capital-transaction-list"><summary>Virginia | Top {len(t["va"])} of {t["va_eligible"]:,} eligible offerings</summary>'
        +rank_table(t["va"],False)+'</details>'
        f'<p class="sources">{t["unresolved_amendments"]:,} amendments could not be linked to an initial notice in the captured archive; '
        f'{t["ambiguous_chains"]:,} offering chains with activity in the quarter had competing terminal filings. {t["unknown_prior"]:,} otherwise eligible chains had unknown reported amounts and {t["no_positive_change"]:,} reported no positive increase. These are excluded. Counts are statewide; historical aggregate tables retain their initial-notice methodology.</p></section>')

PERIOD_LABELS={"5yr":"5 years","3yr":"3 years","1yr":"1 year","6m":"6 months","3m":"3 months","archive":"Available archive"}

def locality_snapshot(rows, coverage):
    vals=[]
    for r in rows:
        sold=sum(c["sold"] for c in r["categories"].values())
        known=sum(c["sold_known"] for c in r["categories"].values())
        vals.append((r,sold,known))
    maxsold=max([n for r,n,k in vals]+[1])
    maxcount=max([r["notices"] for r,n,k in vals]+[1])
    def level(v,m):
        return 0 if not v else min(4,1+int(v*4/m))
    result=[]
    for r,sold,known in sorted(vals,key=lambda v:(-v[0]["notices"],FIPS[v[0]["fips"]])):
        name=FIPS[r["fips"]]
        sold_caption=money(sold) if known else "Not reported"
        label=f'{name}: {r["notices"]} matched new notices; {sold_caption} initially reported sold'
        result.append(dict(fips=r["fips"],name=name,countLevel=level(r["notices"],maxcount),
            dollarLevel=level(sold,maxsold),info=label,
            cells=[r["filings"],r["notices"],r["amendments"],r["tech"]["notices"],money(sold) if known else "—"]))
    return dict(coverage=coverage,rows=result)

def render_locality_map(d):
    geo=json.loads(Path(__file__).with_name("formation-boundaries.json").read_text())
    windows=d.get("locality_periods")
    snapshots={key:locality_snapshot(w["rows"],display_quarters(w["start"] if w["start"]==w["end"] else w["start"]+"–"+w["end"]))
               for key,w in (windows or {}).items()}
    if not snapshots:
        snapshots={"archive":locality_snapshot(d["localities"],display_quarters(d["period"]))}
    default="1yr" if "1yr" in snapshots else next(iter(snapshots))
    active=snapshots[default]
    paths=[]
    for r in sorted(active["rows"],key=lambda v:(v["name"].endswith("City"),v["name"])):
        paths.append(f'<path d="{E(geo["paths"][r["fips"]])}" class="formation-area level-{r["dollarLevel"]}" data-fips="{E(r["fips"])}" data-count-level="{r["countLevel"]}" data-dollar-level="{r["dollarLevel"]}" data-info="{E(r["info"])}" tabindex="0" role="button" aria-label="{E(r["info"])}"><title>{E(r["info"])}</title></path>')
    options="".join(f'<option value="{key}"{" selected" if key==default else ""}{" disabled" if key not in snapshots else ""}>{label}</option>'
                    for key,label in PERIOD_LABELS.items() if key!="archive" or key in snapshots)
    headings=["Locality","Matched filings","New notices","Amendments","Selected-sector notices","Initially reported sold"]
    body="".join(f'<tr data-fips="{E(r["fips"])}"><th scope="row">{E(r["name"])}</th>'
        +"".join(f'<td>{E(c)}</td>' for c in r["cells"])+"</tr>" for r in active["rows"])
    payload=json.dumps(snapshots,ensure_ascii=True,separators=(",",":")).replace("<",r"\u003c")
    return ('<link rel="stylesheet" href="/landscape-reports/formations.css?v=3">'
      '<div class="formation-report capital-map-report"><div class="capital-map-controls"><label>Time range <select id="capital-map-period">'
      +options+'</select></label><label>Heat map metric <select id="capital-map-metric">'
      '<option value="dollar">Initially reported sold (USD)</option><option value="count">New offering notices</option></select></label></div>'
      f'<p id="capital-map-coverage" role="status"><strong>Coverage: {E(active["coverage"])}.</strong></p>'
      f'<div class="formation-map"><svg viewBox="{E(geo["viewBox"])}" role="group" aria-label="Region 2 investment activity heat map">{"".join(paths)}</svg>'
      '<div class="formation-legend"><span><i class="level-0"></i> Zero / no known amount</span><span><i class="level-1"></i> Lower</span><span><i class="level-4"></i> Higher</span></div></div>'
      '<p id="capital-map-info" role="status" aria-live="polite">Select a locality to see its reported investment activity.</p>'
      '<p class="sources">Periods end at the latest SEC quarter covered by this edition. Map shading is relative to the selected period and metric. All issuer categories, including pooled funds and real estate. Dollar shading uses amounts reported sold on initial notices only; no amounts from amendments are added. '
      'Location denotes issuer filing address, not where proceeds were spent. Map boundaries: existing Census TIGER locality geometry.</p></div>'
      '<div class="table-scroll" tabindex="0" role="region" aria-label="Region 2 matched filing activity"><table><thead><tr>'
      +"".join(f'<th scope="col">{E(h)}</th>' for h in headings)+'</tr></thead>'
      f'<tbody id="capital-locality-table">{body}</tbody></table></div>'
      f'<script type="application/json" id="capital-locality-data">{payload}</script>'
      '<script src="/landscape-reports/capital-map.js?v=2" defer></script>')
