"""Collect monthly workplace employment from BLS QCEW quarterly industry slices."""
import argparse
import csv
from datetime import date
import io
import json
from pathlib import Path
from urllib.request import Request, urlopen
from qcew_view import validate_qcew

FIPS = {
    "51005": "Alleghany County", "51009": "Amherst County", "51011": "Appomattox County",
    "51019": "Bedford County", "51023": "Botetourt County", "51031": "Campbell County",
    "51045": "Craig County", "51063": "Floyd County", "51067": "Franklin County",
    "51071": "Giles County", "51121": "Montgomery County", "51155": "Pulaski County",
    "51161": "Roanoke County", "51580": "Covington City", "51680": "Lynchburg City",
    "51750": "Radford City", "51770": "Roanoke City", "51775": "Salem City",
}


def source_url(year, qtr):
    return f"https://data.bls.gov/cew/data/api/{year}/{qtr}/industry/10.csv"


def read_quarter(stream, year, qtr):
    selected = {}
    for row in csv.DictReader(stream):
        code = row.get("area_fips")
        if code not in FIPS or any(row.get(k) != v for k, v in
                (("own_code", "0"), ("industry_code", "10"), ("size_code", "0"))):
            continue
        if code in selected or row.get("year") != str(year) or row.get("qtr") != str(qtr):
            raise ValueError(f"Duplicate or mismatched record: {year} Q{qtr} {code}")
        if row.get("disclosure_code") is None or row["disclosure_code"].strip():
            raise ValueError(f"Suppressed employment: {year} Q{qtr} {code}")
        if row.get("oty_disclosure_code") is None or row["oty_disclosure_code"].strip():
            raise ValueError(f"Suppressed comparable employment: {year} Q{qtr} {code}")
        pairs = []
        for n in range(1, 4):
            current = int(row[f"month{n}_emplvl"])
            prior = current - int(row[f"oty_month{n}_emplvl_chg"])
            if current <= 0 or prior <= 0:
                raise ValueError(f"Invalid total employment: {year} Q{qtr} {code}")
            pairs.append((current, prior))
        selected[code] = pairs
    if set(selected) != set(FIPS):
        raise ValueError(f"Missing Region 2 localities, {year} Q{qtr}: {sorted(set(FIPS)-set(selected))}")
    return [{"month": f"{year}-{(qtr-1)*3+n+1:02}", "jobs": sum(v[n][0] for v in selected.values()),
             "prior_jobs": sum(v[n][1] for v in selected.values()),
             "localities": {k: {"jobs": v[n][0], "prior_jobs": v[n][1]} for k, v in selected.items()}}
            for n in range(3)]


def collect(start_year, end_year, end_quarter, cache=None):
    monthly, sources = [], []
    for year in range(start_year, end_year+1):
        for qtr in range(1, end_quarter+1 if year == end_year else 5):
            url = source_url(year, qtr)
            if cache is not None:
                raw = (cache / f"{year}-q{qtr}.csv").read_bytes()
            else:
                request = Request(url, headers={"User-Agent": "Region2EmploymentBriefing/1.0 (public regional employment analysis)"})
                with urlopen(request, timeout=60) as resp:
                    raw = resp.read()
            monthly += read_quarter(io.StringIO(raw.decode("utf-8-sig")), year, qtr)
            sources.append({"name": f"BLS {year} Q{qtr} all-industry CSV", "url": url})
    return monthly, sources


def apply_monthly(issue, monthly, sources, checked):
    data = issue["qcew"]
    if not monthly:
        raise ValueError("No data; refusing to update issue")
    p = data.get("projection")
    # The first edition is a deliberate backfill of an already reviewed time
    # window. Refuse to silently mix revised annual/outlook and monthly series.
    if p:
        window = [r for r in monthly if r["month"].startswith(str(p["year"])+"-") and int(r["month"][5:]) <= p["months"]]
        if len(window) != p["months"] or sum(r["jobs"] for r in window) != p["current_sum"] or sum(r["prior_jobs"] for r in window) != p["prior_sum"]:
            raise ValueError("Monthly totals differ from published outlook or coverage; review annual/projection before publishing")
    previous = data.get("monthly")
    data["monthly"] = monthly
    data["monthly_checked"] = checked
    data["monthly_sources"] = sources
    data["status"] = "unchanged" if previous == monthly else "updated"
    last = monthly[-1]
    yoy = last["jobs"] - last["prior_jobs"]
    month = date.fromisoformat(last["month"]+"-01").strftime("%B %Y")
    issue["summary"] = f"{month}: {last['jobs']:,} covered jobs; {yoy:+,} ({yoy/last['prior_jobs']:+.2%}) year over year." 
    issue["lead"] = "Observed monthly covered employment across all 18 Region 2 localities, from BLS QCEW. Month-to-month changes are not seasonally adjusted; year-over-year comparisons help account for recurring seasonal patterns."
    if previous is None:
        data["change_note"] = "Monthly series added using the official quarterly files; the annual analysis and outlook are retained as historical context."
    else:
        data["change_note"] = "The monthly employment series is unchanged from the previous collection." if previous == monthly else "Monthly employment observations have changed since the preceding collection; check the source dates and revisions."
    validate_qcew(data)
    return issue


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("issue", type=Path, help="Reviewed QCEW issue to update")
    parser.add_argument("--from-year", type=int, default=2025)
    parser.add_argument("--through", default="2026-06", help="Last complete quarter-end month, YYYY-MM")
    parser.add_argument("--csv-dir", type=Path, help="Optional downloaded official files named YYYY-qN.csv")
    args = parser.parse_args()
    end = date.fromisoformat(args.through+"-01")
    if end.month not in (3, 6, 9, 12) or args.from_year > end.year:
        parser.error("Select a complete quarter and valid year range")
    issue = json.loads(args.issue.read_text())
    monthly, sources = collect(args.from_year, end.year, end.month//3, args.csv_dir)
    updated = apply_monthly(issue, monthly, sources, date.today().isoformat())
    args.issue.write_text(json.dumps(updated, indent=2, ensure_ascii=False)+"\n")
    print(updated["summary"])

if __name__ == "__main__":
    main()
