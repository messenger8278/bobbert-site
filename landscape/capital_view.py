"""Render capital activity and selected public filings, with filing and match limitations."""
from datetime import datetime
from html import escape
from urllib.parse import urlsplit
import re
from qcew_monthly import FIPS
from capital.labels import display_quarters
from capital_transactions_view import render_transactions, validate_transactions, render_locality_map

CATS={"other_issuer":"Other specified issuers","investment_fund":"Pooled investment funds","real_estate":"Real estate","unspecified":"Unspecified / other"}
def validate_capital(d):
    def check_stats(s):
        for k in ("filings","notices","amendments","issuers"):
            if type(s[k]) is not int or s[k]<0:
                raise ValueError("Invalid capital count")
        if s["notices"]+s["amendments"]!=s["filings"] or s["issuers"]>s["filings"] or set(s["categories"])!=set(CATS):
            raise ValueError("Invalid capital totals")
        if sum(x["notices"] for x in s["categories"].values())!=s["notices"] or s["tech"]["notices"]>s["categories"]["other_issuer"]["notices"]:
            raise ValueError("Invalid capital classifications")
        for v in [*s["categories"].values(),s["tech"]]:
            if any(type(v[k]) is not int or v[k]<0 for k in ("notices","sold_known","offering_known","sold","offered")) or max(v["sold_known"],v["offering_known"])>v["notices"]:
                raise ValueError("Invalid capital dollar/count coverage")
    for k in ("va","region"): check_stats(d[k])
    if d["matched"]+d["unmatched"]!=d["va"]["filings"] or d["region"]["filings"]>d["matched"] or min(d["matched"],d["unmatched"])<0:
        raise ValueError("Invalid geographic coverage")
    qs=d["quarters"]
    if len(qs)!=d["archive_count"] or not qs or qs[-1]["period"]!=d["latest_quarter"]:
        raise ValueError("Invalid quarter coverage")
    ordinals=[]
    for r in qs:
        m=re.fullmatch(r"(\d{4})Q([1-4])",r["period"])
        if not m: raise ValueError("Invalid quarter")
        ordinals.append(int(m[1])*4+int(m[2]))
        check_stats(r["va"]); check_stats(r["region"])
    if ordinals!=list(range(ordinals[0],ordinals[-1]+1)):
        raise ValueError("Nonconsecutive quarters")
    for k in ("va","region"):
        for n in ("filings","notices","amendments"):
            if sum(r[k][n] for r in qs)!=d[k][n]: raise ValueError("Quarter totals mismatch")
    if set(r["fips"] for r in d["localities"])!=set(FIPS) or len(d["localities"])!=len(FIPS):
        raise ValueError("Region 2 locality inventory mismatch")
    for r in d["localities"]: check_stats(r)
    for k in ("filings","notices","amendments"):
        if sum(r[k] for r in d["localities"])!=d["region"][k]: raise ValueError("Locality totals mismatch")
    if "locality_periods" in d:
        expected={key:n for key,n in (("5yr",20),("3yr",12),("1yr",4),("6m",2),("3m",1)) if len(qs)>=n}
        if set(d["locality_periods"])!=set(expected):
            raise ValueError("Locality period inventory mismatch")
        for key,n in expected.items():
            window=d["locality_periods"][key]
            rows=window["rows"]
            if window["start"]!=qs[-n]["period"] or window["end"]!=qs[-1]["period"] or len(rows)!=len(FIPS) or {r["fips"] for r in rows}!=set(FIPS):
                raise ValueError("Locality period coverage mismatch")
            for r in rows: check_stats(r)
            for k in ("filings","notices","amendments"):
                if sum(r[k] for r in rows)!=sum(q["region"][k] for q in qs[-n:]):
                    raise ValueError("Locality period count mismatch")
            for c in CATS:
                for k in ("notices","sold","sold_known","offered","offering_known"):
                    if sum(r["categories"][c][k] for r in rows)!=sum(q["region"]["categories"][c][k] for q in qs[-n:]):
                        raise ValueError("Locality period classification mismatch")
            for k in ("notices","sold","sold_known","offered","offering_known"):
                if sum(r["tech"][k] for r in rows)!=sum(q["region"]["tech"][k] for q in qs[-n:]):
                    raise ValueError("Locality period selected-sector mismatch")
    if sum(r["va"] for r in d["sectors"])!=d["va"]["tech"]["notices"] or sum(r["region"] for r in d["sectors"])!=d["region"]["tech"]["notices"]:
        raise ValueError("Sector totals mismatch")
    if "transactions" in d:
        validate_transactions(d["transactions"])
        if d["transactions"]["quarter"]!=d["latest_quarter"]: raise ValueError("Investor transaction quarter mismatch")
    for k in ("sec_checked","census_checked"):
        if not datetime.fromisoformat(d[k]).tzinfo: raise ValueError("Source check must be timezone-aware")
    if len(d["sources"])<2 or any(urlsplit(s["url"]).scheme!="https" or not s["name"].strip() for s in d["sources"]):
        raise ValueError("Capital source links required")

def fmt_money(n):
    return f"${n:,.0f}"

def table(headers,rows,label):
    h="".join(f'<th scope="col">{escape(str(v))}</th>' for v in headers)
    body="".join('<tr><th scope="row">'+escape(str(row[0]))+'</th>'+''.join(f'<td>{escape(str(v))}</td>' for v in row[1:])+'</tr>' for row in rows)
    return f'<div class="table-scroll" tabindex="0" role="region" aria-label="{escape(label,quote=True)}"><table><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table></div>'

def render_capital(d):
    validate_capital(d)
    v,r=d["va"],d["region"]
    latest=d["quarters"][-1]
    rate=d["matched"]/v["filings"] if v["filings"] else 0
    out=['<link rel="stylesheet" href="/landscape-reports/employment.css?v=1"><link rel="stylesheet" href="/landscape-reports/capital.css?v=6">',
         f'<section class="block capital-edition"><h2>{escape(display_quarters(d["latest_quarter"]))} Edition</h2><div class="capital-edition-meta"><div><strong>Quarterly publication</strong><span>Historical analysis through {escape(display_quarters(d["latest_quarter"]))}</span></div><div><strong>Weekly updates</strong><span>Not yet available — EDGAR incremental ingestion is pending.</span></div></div></section>',
         f'<section class="block"><h2>Five-year baseline | {escape(display_quarters(d["period"]))}</h2><div class="employment-metrics">']
    for label,n in [("Virginia new notices",v["notices"]),("Region 2 matched new notices",r["notices"]),("Region 2 matched issuers",r["issuers"]),("Region 2 selected-sector notices",r["tech"]["notices"])]:
        out.append(f'<div><strong>{n:,}</strong><span>{escape(label)}</span></div>')
    out.append(f'</div><p><strong>Geographic coverage:</strong> {d["matched"]:,} of {v["filings"]:,} Virginia filings matched to a county or independent city ({rate:.1%}); {d["unmatched"]:,} remain unresolved statewide. Region 2 counts are identified filings only, not complete regional totals.</p></section>')
    out.append(f'<section class="block"><h2>Latest released quarter | {escape(display_quarters(d["latest_quarter"]))}</h2>'
               f'<p>{latest["va"]["notices"]:,} new statewide notices and {latest["va"]["amendments"]:,} amendments; '
               f'{latest["region"]["notices"]:,} identified new notices and {latest["region"]["amendments"]:,} amendments in Region 2. '
               'The quarterly archive does not cover the current month. An incremental EDGAR feed is not yet implemented.</p>')
    recent=d["quarters"][-8:]
    out.append('<div class="capital-charts">')
    for key,label in (("va","Virginia"),("region","Region 2 matched subset")):
        mx=max(1,max(q[key]["notices"] for q in recent))
        out.append(f'<div class="capital-chart"><h3>{label} — new notices</h3>')
        for q in recent:
            n=q[key]["notices"]
            out.append(f'<div class="capital-bar-row"><span>{escape(display_quarters(q["period"]))}</span><span class="capital-track" aria-hidden="true"><span style="width:{100*n/mx:.2f}%"></span></span><strong>{n:,}</strong></div>')
        out.append('</div>')
    out.append('</div><p class="sources">The two series use independent horizontal scales; compare changes within each geography.</p><details class="capital-history"><summary>View all quarterly observations</summary>')
    out.append(table(["Quarter","Virginia new notices","VA amendments","Region 2 new notices","Region 2 amendments"],
         [(display_quarters(q["period"]),f'{q["va"]["notices"]:,}',f'{q["va"]["amendments"]:,}',f'{q["region"]["notices"]:,}',f'{q["region"]["amendments"]:,}') for q in reversed(d["quarters"])],"Quarterly filing activity"))
    out.append('</details></section><section class="block"><h2>Capital activity by issuer classification</h2><p>Initial notices only. Dollar values are reported amounts sold at the first notice, not final proceeds or net capital flows. Amounts for pooled funds may include capital managed outside Virginia.</p>')
    out.append(table(["Classification","VA new notices","VA initially reported sold","Region 2 new notices","Region 2 initially reported sold"],
          [(label,f'{v["categories"][c]["notices"]:,}',fmt_money(v["categories"][c]["sold"]) if v["categories"][c]["sold_known"] else "—",
            f'{r["categories"][c]["notices"]:,}',fmt_money(r["categories"][c]["sold"]) if r["categories"][c]["sold_known"] else "—") for c,label in CATS.items()], "Initial reported amounts sold"))
    out.append(table(["Classification","VA known offering amount","VA notices with known amount","Region 2 known offering amount","Region 2 notices with known amount"],
          [(label,fmt_money(v["categories"][c]["offered"]) if v["categories"][c]["offering_known"] else "—",
            f'{v["categories"][c]["offering_known"]:,} / {v["categories"][c]["notices"]:,}',
            fmt_money(r["categories"][c]["offered"]) if r["categories"][c]["offering_known"] else "—",
            f'{r["categories"][c]["offering_known"]:,} / {r["categories"][c]["notices"]:,}') for c,label in CATS.items()], "Initial known offering amounts"))
    out.append('<p>Offered amounts exclude indefinite or missing amounts; they represent intended offering sizes, not amounts sold. Other specified issuers are not necessarily operating companies, startups or venture-backed firms. Real estate and pooled funds are classified separately; unspecified issuers are retained rather than inferred.</p></section>')
    out.append('<section class="block"><h2>Selected technology and innovation sectors</h2><p>Counts exclude pooled funds, real estate and unspecified issuers. These six SEC industry labels do not cover every technology company or establish a venture round.</p>')
    out.append(table(["Sector","Virginia new notices","Region 2 matched new notices"],[(s["sector"],s["va"],s["region"]) for s in sorted(d["sectors"],key=lambda s:-s["va"])],"Selected sector activity"))
    out.append("</section>")
    if "transactions" in d:
        out.append(render_transactions(d["transactions"],latest))
    out.append('<section class="block"><details class="capital-localities" open><summary>Investments by Locality</summary><p>Exact Census address matches only. Zero means no matched filings in this snapshot, not confirmed absence of private offerings.</p>')
    out.append(render_locality_map(d))
    out.append('</details></section><section class="block"><details class="capital-sources"><summary>Sources and methodology</summary><p>Form D is a notice of an exempt securities offering, not proof of a completed raise or a current investment opportunity. '
               'Amounts reported on amendments are cumulative; they are counted as filings but not added to initial notice dollar totals. Quarterly transaction rankings use the change between the last unambiguous filing in the quarter and the last filing before the quarter in each complete observed chain (zero baseline for new offerings). '
               'The reporting address is the primary issuer address, not the investor location or evidence of where proceeds were deployed. '
               'Distinct issuer counts use SEC CIKs. Current Census TIGER address-range matches are approximate and may not reflect historical boundaries. '
               'No fundraising recommendations or issuer contact details are included.</p>')
    out.append(f'<p>SEC archive index checked {escape(d["sec_checked"][:10])}; Census results recorded {escape(d["census_checked"][:10])}. '
               f'{d["archive_count"]} quarterly archives; geocoder benchmark {escape(d["census_benchmark"])} / {escape(d["census_vintage"])}.</p>')
    out.append('<p class="sources">'+ " · ".join(f'<a href="{escape(s["url"],quote=True)}">{escape(s["name"])}</a>' for s in d["sources"])+'</p></details></section>')
    return "".join(out)
