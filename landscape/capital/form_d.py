"""Collect SEC quarterly Form D data into a private, reproducible research snapshot."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone, date
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
import hashlib
import io
import json
from pathlib import Path
import re
import time
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
import zipfile

SOURCE = "https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets"
DOCS = "https://www.sec.gov/files/Form_D.pdf"
REGION2 = set("51005 51009 51011 51019 51023 51031 51045 51063 51067 51071 51121 51155 51161 51580 51680 51750 51770 51775".split())
QUARTER = re.compile(r"(\d{4})q([1-4])_d\.zip$", re.I)

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = {}
    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        url = urljoin(SOURCE, dict(attrs).get("href", ""))
        match = QUARTER.search(urlsplit(url).path)
        if match and urlsplit(url).hostname == "www.sec.gov" and urlsplit(url).scheme == "https":
            self.urls[f"{match[1]}Q{match[2]}"] = url

def get(url, user_agent):
    time.sleep(0.3)
    with urlopen(Request(url, headers={"User-Agent": user_agent, "Accept-Encoding": "identity"}), timeout=90) as response:
        return response.read()

def table(z, name, required):
    files = [n for n in z.namelist() if Path(n).stem.upper() == name and Path(n).suffix.lower() in {".txt", ".tsv"}]
    if len(files) != 1:
        raise ValueError(f"Expected one SEC table {name}, got {files}")
    with z.open(files[0]) as raw:
        reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""), delimiter="\t")
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"{name}: missing columns {required - set(reader.fieldnames or [])}")
        yield from reader

def money(v):
    try:
        n = Decimal(v.strip())
        return int(n) if n.is_finite() and n >= 0 and n == n.to_integral_value() else None
    except (InvalidOperation, AttributeError, ValueError):
        return None

def filing_day(v):
    for fmt in ("%d-%b-%Y", "%d-%b-%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(v, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"Unknown SEC filing date: {v}")

def yes(v):
    return v.strip().lower() in {"true", "yes", "y", "1"}

def classify(o):
    industry = o["INDUSTRYGROUPTYPE"].strip().casefold()
    if yes(o.get("ISPOOLEDINVESTMENTFUNDTYPE", "")) or o.get("INVESTMENTFUNDTYPE", "").strip() or "pooled investment" in industry:
        return "investment_fund"
    if industry in {"commercial", "residential"} or any(s in industry for s in ("real estate", "reits", "realestate")):
        return "real_estate"
    if not industry or industry == "other":
        return "unspecified"
    return "other_issuer"

def read_archive(path):
    with zipfile.ZipFile(path) as z:
        submissions = {r["ACCESSIONNUMBER"]: r for r in table(z, "FORMDSUBMISSION", {"ACCESSIONNUMBER","FILING_DATE","SUBMISSIONTYPE"})}
        issuers = {}
        for r in table(z, "ISSUERS", {"ACCESSIONNUMBER","IS_PRIMARYISSUER_FLAG","CIK","ENTITYNAME","CITY","STATEORCOUNTRY","ZIPCODE","STREET1"}):
            if yes(r["IS_PRIMARYISSUER_FLAG"]) and r["STATEORCOUNTRY"].strip().upper() == "VA":
                if r["ACCESSIONNUMBER"] in issuers:
                    raise ValueError("Multiple Virginia primary issuers for accession")
                issuers[r["ACCESSIONNUMBER"]] = r
        seen = set()
        for o in table(z, "OFFERING", {"ACCESSIONNUMBER","INDUSTRYGROUPTYPE","PREVIOUSACCESSIONNUMBER","TOTALOFFERINGAMOUNT","TOTALAMOUNTSOLD"}):
            a = o["ACCESSIONNUMBER"]
            if a not in issuers:
                continue
            if a in seen or a not in submissions:
                raise ValueError(f"Duplicate offering or missing submission: {a}")
            seen.add(a)
            i, s = issuers[a], submissions[a]
            yield dict(accession=a, cik=i["CIK"], entity=i["ENTITYNAME"], city=i["CITY"],
                       zip=i["ZIPCODE"], street=i["STREET1"], state="VA",
                       filed=filing_day(s["FILING_DATE"]), form=s["SUBMISSIONTYPE"].strip().upper(),
                       previous=o["PREVIOUSACCESSIONNUMBER"].strip(), sector=o["INDUSTRYGROUPTYPE"],
                       category=classify(o), offering_amount=money(o["TOTALOFFERINGAMOUNT"]),
                       amount_sold=money(o["TOTALAMOUNTSOLD"]), first_sale=o.get("SALE_DATE",""))
        if seen != set(issuers):
            raise ValueError(f"Missing offerings for {len(set(issuers)-seen)} Virginia filings")

def county_lookup(path):
    """Optional reviewed accession-to-county FIPS file; no guessing from postal city."""
    if not path:
        return {}
    with path.open(newline="") as f:
        rows = {}
        for r in csv.DictReader(f):
            a, code = r["accession"].strip(), r["county_fips"].strip()
            if not re.fullmatch(r"51\d{3}", code) or (a in rows and rows[a] != code):
                raise ValueError(f"Invalid/conflicting county match for {a}")
            rows[a] = code
        return rows

def summarize(rows):
    # Initial filings only: reported sold at first notice, not final proceeds.
    # Amendments remain in the snapshot; we never sum their cumulative amounts.
    new = [r for r in rows if r["form"] == "D"]
    groups = defaultdict(list)
    for r in new:
        groups[(r["filed"][:7], r["category"], r["sector"])].append(r)
    series = []
    for (month, category, sector), items in sorted(groups.items()):
        sold = [r["amount_sold"] for r in items if r["amount_sold"] is not None]
        offered = [r["offering_amount"] for r in items if r["offering_amount"] is not None]
        series.append(dict(month=month, category=category, sector=sector, new_notices=len(items),
                           known_sold_count=len(sold), initial_reported_sold=sum(sold) if sold else None,
                           known_offering_count=len(offered), initial_reported_offering=sum(offered) if offered else None))
    return dict(filings=len(rows), new_notices=len(new), amendments=sum(r["form"]=="D/A" for r in rows),
                other_forms=sum(r["form"] not in {"D","D/A"} for r in rows),
                distinct_issuer_ciks=len({r["cik"] for r in rows if r["cik"]}),
                categories=dict(Counter(r["category"] for r in new)), monthly=series)

def audit(rows, county):
    matched = [r for r in rows if r["accession"] in county]
    regional = [r for r in matched if county[r["accession"]] in REGION2]
    return dict(virginia=summarize(rows), region2_reviewed_subset=summarize(regional) if matched else None,
                county_matched=len(matched), county_unmatched=len(rows)-len(matched),
                geography_note="State is primary issuer filing address, not investor location. Region 2 contains only county-matched filing addresses.",
                region2_by_county={code: summarize([r for r in regional if county[r["accession"]] == code]) for code in sorted({county[r["accession"]] for r in regional})},
                issuer_cities=dict(Counter(r["city"].strip().upper() for r in rows).most_common()),
                methodology="New Form D notices only in dollar totals; amendments counted separately. Initial amounts sold are neither final proceeds nor necessarily cash received in the filing month. Funds and real estate isolated; other issuers are not necessarily startups.")

def run(args):
    root = args.output.resolve()
    repo = Path(__file__).resolve().parents[2]
    if root == repo or repo in root.parents:
        raise ValueError("Use a private output folder outside the public repository")
    root.mkdir(parents=True, exist_ok=True)
    cache = root / "archives"
    cache.mkdir(exist_ok=True)
    if not args.offline:
        parser = Links()
        parser.feed(get(SOURCE, args.user_agent).decode("utf-8"))
        urls = parser.urls
    else:
        urls = {p.stem: "" for p in cache.glob("????Q?.zip")}
    expected = [f"{year}Q{q}" for year in range(args.start, args.end+1) for q in range(1,5) if f"{year}Q{q}" <= args.through and f"{year}Q{q}" >= args.since]
    if not expected or set(expected)-set(urls):
        raise ValueError(f"Required archives missing: {sorted(set(expected)-set(urls))}")
    prior_path = root / "audit.json"
    prior = json.loads(prior_path.read_text()) if prior_path.exists() else {}
    prior_archives = {a["quarter"]: a for a in prior.get("archives", [])}
    all_rows, manifest = {}, []
    for quarter in expected:
        p = cache / (quarter + ".zip")
        if not p.exists():
            data = get(urls[quarter], args.user_agent)
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if z.testzip():
                    raise ValueError(f"Corrupt archive: {quarter}")
            p.write_bytes(data)
        rows = list(read_archive(p))
        for r in rows:
            a = r["accession"]
            if a in all_rows and all_rows[a] != r:
                raise ValueError(f"Conflicting repeated accession: {a}")
            all_rows[a] = r
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        old = prior_archives.get(quarter, {})
        manifest.append(dict(quarter=quarter, url=urls[quarter] or (old.get("url") if old.get("sha256") == digest else None), sha256=digest, virginia_filings=len(rows)))
        print(f"{quarter}: {len(rows)} Virginia filings")
    rows = sorted(all_rows.values(), key=lambda r: (r["filed"], r["accession"]))
    if not rows:
        raise ValueError("No Virginia filings: verify source/schema before interpreting")
    result = audit(rows, county_lookup(args.counties))
    now = datetime.now(timezone.utc).isoformat()
    checked = (prior.get("source_checked_at") or (prior.get("generated_at") if prior.get("mode") == "archive index checked" else None)) if args.offline else now
    if args.offline and [(a["quarter"],a["sha256"]) for a in manifest] != [(a["quarter"],a["sha256"]) for a in prior.get("archives", [])]:
        checked = None
    result.update(source=SOURCE, documentation=DOCS, archives=manifest, generated_at=now, source_checked_at=checked,
                  mode="cached replay" if args.offline else "archive index checked", status="research baseline",
                  period=f"{expected[0]}–{expected[-1]}")
    # Only complete validated runs overwrite previous output.
    for name, value in (("audit.json", json.dumps(result, indent=2)+"\n"),
                        ("filings.jsonl", "".join(json.dumps(r)+"\n" for r in rows))):
        temp = root / (name+".tmp")
        temp.write_text(value, encoding="utf-8")
        temp.replace(root/name)
    print(f"Audit saved: {root/'audit.json'}")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--since", default="2021Q4")
    p.add_argument("--through", default="2026Q3")
    p.add_argument("--user-agent", default="RBIA Landscape Reports navigator@rbtc.tech")
    p.add_argument("--counties", type=Path, help="Reviewed CSV: accession,county_fips")
    p.add_argument("--offline", action="store_true", help="Replay previously downloaded archives")
    args = p.parse_args()
    if not re.fullmatch(r"\d{4}Q[1-4]", args.since) or not re.fullmatch(r"\d{4}Q[1-4]", args.through):
        p.error("Use YYYYQn quarters")
    args.start, args.end = int(args.since[:4]), int(args.through[:4])
    run(args)

if __name__ == "__main__":
    main()
