"""Render frozen, reviewed QCEW employment snapshots; not vacancy counts."""
from datetime import date
from html import escape
from urllib.parse import urlsplit


def validate_qcew(data):
    date.fromisoformat(data["analysis_date"])
    years = data["annual"]
    if len(years) != 4 or any(type(r["year"]) is not int or type(r["jobs"]) is not int or r["jobs"] <= 0 for r in years):
        raise ValueError("QCEW requires four positive annual employment levels")
    if [r["year"] for r in years] != list(range(years[0]["year"], years[0]["year"] + 4)):
        raise ValueError("QCEW annual years must be consecutive")
    if data["status"] not in ("baseline", "unchanged", "updated", "unverified"):
        raise ValueError("Invalid QCEW source-check status")
    if not data["change_note"].strip() or not data["sources"]:
        raise ValueError("QCEW change note and sources required")
    for source in data["sources"]:
        if urlsplit(source["url"]).scheme != "https" or not source["name"].strip():
            raise ValueError("Invalid QCEW source")
    p = data.get("projection")
    if p and (p["year"] != years[-1]["year"] + 1 or p["months"] not in (3, 6, 9, 12)
              or any(type(p[k]) is not int or p[k] <= 0 for k in ("current_sum", "prior_sum"))):
        raise ValueError("Projection requires corresponding complete-quarter employment sums")

    if "monthly" in data:
        date.fromisoformat(data["monthly_checked"])
        monthly = data["monthly"]
        if not monthly or not data.get("monthly_sources"):
            raise ValueError("Monthly series must have source links")
        previous = None
        for r in monthly:
            month = date.fromisoformat(r["month"] + "-01")
            ordinal = month.year * 12 + month.month
            if previous is not None and ordinal != previous + 1:
                raise ValueError("Monthly observations must be consecutive and unique")
            previous = ordinal
            locations = r["localities"]
            expected = {"51005", "51009", "51011", "51019", "51023", "51031", "51045", "51063", "51067", "51071", "51121", "51155", "51161", "51580", "51680", "51750", "51770", "51775"}
            if set(locations) != expected:
                raise ValueError("Incomplete monthly locality coverage")
            for k in ("jobs", "prior_jobs"):
                if any(type(v[k]) is not int or v[k] <= 0 for v in locations.values()) or r[k] != sum(v[k] for v in locations.values()):
                    raise ValueError("Invalid locality totals")
        for source in data["monthly_sources"]:
            if urlsplit(source["url"]).scheme != "https" or not source["name"].strip():
                raise ValueError("Invalid monthly data source")


def render_monthly(data):
    monthly = data.get("monthly")
    if not monthly:
        return '<section class="block"><h2>Monthly employment</h2><p>Monthly observations have not yet been loaded. The annual baseline is shown below; no individual monthly counts have been estimated from annual or six-month totals.</p></section>'
    from qcew_monthly import FIPS
    def fmt_month(m):
        return date.fromisoformat(m + "-01").strftime("%B %Y")
    last = monthly[-1]
    before = monthly[-2] if len(monthly) > 1 else None
    yoy = last["jobs"] - last["prior_jobs"]
    mom = last["jobs"] - before["jobs"] if before else None
    headline = f'<strong>{last["jobs"]:,}</strong> covered jobs · {yoy:+,} ({yoy/last["prior_jobs"]:+.2%}) year over year'
    if mom is not None:
        headline += f' · {mom:+,} ({mom/before["jobs"]:+.2%}) month over month'
    rows = []
    for i, r in reversed(list(enumerate(monthly))):
        delta = r["jobs"] - r["prior_jobs"]
        mo = r["jobs"] - monthly[i-1]["jobs"] if i else None
        mo_text = f"{mo:+,}" if mo is not None else "—"
        rows.append(f'<tr><th scope="row">{fmt_month(r["month"])}</th><td>{r["jobs"]:,}</td><td>{mo_text}</td><td>{r["prior_jobs"]:,}</td><td>{delta:+,}</td><td>{delta/r["prior_jobs"]:+.2%}</td></tr>')
    loc = []
    for k, name in sorted(FIPS.items(), key=lambda item: item[1]):
        r = last["localities"][k]
        delta = r["jobs"] - r["prior_jobs"]
        mo = r["jobs"] - before["localities"][k]["jobs"] if before else None
        mo_text = f"{mo:+,}" if mo is not None else "—"
        loc.append(f'<tr><th scope="row">{escape(name)}</th><td>{r["jobs"]:,}</td><td>{mo_text}</td><td>{delta:+,}</td><td>{delta/r["prior_jobs"]:+.2%}</td></tr>')
    sources = " · ".join(f'<a href="{escape(s["url"], quote=True)}">{escape(s["name"])}</a>' for s in data["monthly_sources"])
    return (f'<section class="block"><h2>{fmt_month(last["month"])} employment snapshot</h2><p>{headline}</p>'
            f'<p>Latest observed month, checked {escape(data["monthly_checked"])}. These are workplace jobs, not gross hires. Month-over-month changes are not seasonally adjusted.</p></section>'
            '<section class="block"><h2>Region 2 monthly employment</h2><div class="table-scroll" tabindex="0" role="region" aria-label="Monthly employment">'
            '<table><thead><tr><th scope="col">Observation month</th><th scope="col">Covered jobs</th><th scope="col">MoM jobs</th><th scope="col">Prior-year jobs</th><th scope="col">YoY jobs</th><th scope="col">YoY growth</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody></table></div><p>Prior-year counts are derived from exact disclosed BLS year-over-year change fields. They may differ from older published vintages due to revisions.</p></section>'
            f'<section class="block"><h2>Locality employment: {fmt_month(last["month"])}</h2><div class="table-scroll" tabindex="0" role="region" aria-label="Employment by locality">'
            '<table><thead><tr><th scope="col">Locality</th><th scope="col">Covered jobs</th><th scope="col">MoM jobs</th><th scope="col">YoY jobs</th><th scope="col">YoY growth</th></tr></thead><tbody>'
            + "".join(loc) + '</tbody></table></div><p class="sources">' + sources + '</p></section>')


def render_qcew(data):
    validate_qcew(data)
    def e(s):
        return escape(str(s), quote=True)
    annual = data["annual"]
    rows = []
    for i, row in enumerate(annual):
        change = row["jobs"] - annual[i-1]["jobs"] if i else None
        growth = f'{change / annual[i-1]["jobs"]:+.2%}' if i else "—"
        rows.append(f'<tr><th scope="row">{row["year"]}</th><td>{row["jobs"]:,}</td><td>{change:+,}</td><td>{growth}</td></tr>' if i else
                    f'<tr><th scope="row">{row["year"]}</th><td>{row["jobs"]:,}</td><td>Baseline</td><td>—</td></tr>')
    projection = data.get("projection")
    outlook = ""
    if projection:
        rate = projection["current_sum"] / projection["prior_sum"] - 1
        exact = annual[-1]["jobs"] * (1 + rate)
        projected_jobs = round(exact / 100) * 100
        projected_gain = round((exact - annual[-1]["jobs"]) / 100) * 100
        outlook = (f'<section class="block"><h2>{projection["year"]} outlook (analyst projection)</h2>'
                   f'<p>First {projection["months"]} months: {rate:+.2%} versus corresponding prior-year months. '
                   f'If that rate holds, annual average employment would be approximately {projected_jobs:,}, '
                   f'a net change of {projected_gain:+,} jobs. Rounded independently to the nearest hundred.</p>'
                   '<p>This is an extrapolation, not an official BLS estimate or forecast. It does not adjust for later revisions or hiring changes.</p></section>')
    sources = " · ".join(f'<a href="{e(s["url"])}">{e(s["name"])}</a>' for s in data["sources"])
    insights = "".join(f'<li>{e(s)}</li>' for s in data.get("insights", []))
    return (render_monthly(data) + f'<section class="block"><h2>Updates from the previous report</h2><p>{e(data["change_note"])}</p>'
            f'<p>Underlying analysis dated {e(data["analysis_date"])}. Available observations: {e(data["period"])}.</p></section>'
            '<section class="block"><h2>Annual covered employment</h2><div class="table-scroll" tabindex="0" role="region" aria-label="Annual covered employment">'
            '<table><thead><tr><th scope="col">Year</th><th scope="col">Average jobs</th><th scope="col">Net change</th><th scope="col">Growth</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody></table></div></section>' + outlook +
            (f'<section class="block"><h2>Industry and ownership signals</h2><ul>{insights}</ul></section>' if insights else "") +
            '<section class="block"><h2>Sources and methodology</h2><p>QCEW counts covered jobs at workplaces in 13 counties and five independent cities in GO Virginia Region 2, not unique employees, current vacancies or gross hiring. BLS publishes quarterly. '
            'The report is reviewed weekly; dates of observations and analysis are separate from publication. Suppressed values are not counted as zero. Independent analysis, not BLS-endorsed.</p>'
            f'<p class="sources">{sources}</p></section>')
