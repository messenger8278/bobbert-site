"""Freeze Investor Digest edition with aggregate statistics and selected public filings from the private SEC/Census audit."""
import argparse
from collections import Counter
import csv
from datetime import date
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from form_d import audit, county_lookup, REGION2, SOURCE, DOCS
from labels import display_quarters
from transactions import rank, load_terms

CENSUS = "https://geocoding.geo.census.gov/geocoder/Geocoding_Services_API.html"
TECH = {"Other Technology","Computers","Telecommunications","Biotechnology","Pharmaceuticals","Manufacturing"}
CATEGORIES = ["other_issuer","investment_fund","real_estate","unspecified"]

def stats(records):
    new = [r for r in records if r["form"]=="D"]
    tech = [r for r in new if r["category"]=="other_issuer" and r["sector"] in TECH]
    def counts(rs):
        return dict(notices=len(rs),sold_known=sum(r["amount_sold"] is not None for r in rs),
                    sold=sum(r["amount_sold"] for r in rs if r["amount_sold"] is not None),
                    offering_known=sum(r["offering_amount"] is not None for r in rs),
                    offered=sum(r["offering_amount"] for r in rs if r["offering_amount"] is not None))
    return dict(filings=len(records),notices=len(new),amendments=sum(r["form"]=="D/A" for r in records),
                issuers=len({r["cik"] for r in records if r["cik"]}),tech=counts(tech),
                categories={c:counts([r for r in new if r["category"]==c]) for c in CATEGORIES})

def quarter(day):
    return f"{day[:4]}Q{(int(day[5:7])-1)//3+1}"

def prepare(root, day):
    a=json.loads((root/"audit.json").read_text())
    g=json.loads((root/"geocode-audit.json").read_text())
    rows=[json.loads(s) for s in (root/"filings.jsonl").read_text().splitlines()]
    counties=county_lookup(root/"counties.csv")
    acc={r["accession"] for r in rows}
    if len(acc)!=len(rows) or not set(counties)<=acc:
        raise ValueError("Duplicate filings or unknown county match")
    if len(rows)!=a["virginia"]["filings"] or len(rows)!=g["total_filings"] or len(counties)!=a["county_matched"] or len(counties)!=g["exact_filing_matches"]:
        raise ValueError("Audit and filing/geocode inventory disagree")
    regional=[r for r in rows if counties.get(r["accession"]) in REGION2]
    if len(regional)!=g["region2_filings"] or len(regional)!=a["region2_reviewed_subset"]["filings"]:
        raise ValueError("Region 2 audit mismatch")
    quarters=[r["quarter"] for r in a["archives"]]
    if not quarters or not a.get("source_checked_at") or not g.get("response_recorded_at"):
        raise ValueError("Missing source check dates or archive coverage")
    if set(quarter(r["filed"]) for r in rows)-set(quarters):
        raise ValueError("Filing date outside archive coverage; review late filings before publishing")
    va, region=stats(rows),stats(regional)
    periods=[dict(period=q,va=stats([r for r in rows if quarter(r["filed"])==q]),
                  region=stats([r for r in regional if quarter(r["filed"])==q])) for q in quarters]
    loc=[dict(fips=c,**stats([r for r in regional if counties[r["accession"]]==c])) for c in sorted(REGION2)]
    locality_periods={}
    for key,n in (("5yr",20),("3yr",12),("1yr",4),("6m",2),("3m",1)):
        if len(quarters)<n:
            continue
        window=set(quarters[-n:])
        locality_periods[key]=dict(start=quarters[-n],end=quarters[-1],rows=[
            dict(fips=c,**stats([r for r in regional if counties[r["accession"]]==c and quarter(r["filed"]) in window]))
            for c in sorted(REGION2)])
    sectors=[dict(sector=s,va=sum(r["form"]=="D" and r["category"]=="other_issuer" and r["sector"]==s for r in rows),
                  region=sum(r["form"]=="D" and r["category"]=="other_issuer" and r["sector"]==s for r in regional)) for s in sorted(TECH)]
    ranked=rank(rows,counties,load_terms(root,a["archives"],acc),quarter=quarters[-1])
    data=dict(transactions=ranked,period=a["period"],latest_quarter=quarters[-1],archive_count=len(quarters),va=va,region=region,
              matched=len(counties),unmatched=len(rows)-len(counties),quarters=periods,localities=loc,locality_periods=locality_periods,sectors=sectors,
              sec_checked=a["source_checked_at"],census_checked=g["response_recorded_at"],
              census_benchmark=g["benchmark"],census_vintage=g["vintage"],
              sources=[dict(name="SEC Form D quarterly datasets",url=SOURCE),dict(name="SEC Form D data dictionary",url=DOCS),
                       dict(name="U.S. Census Geocoding Services",url=CENSUS)])
    return dict(report_type="capital",title="Investor Digest",
        summary=f"{display_quarters(quarters[-1])} Edition. Curated for our Investor Members and Ecosystem Partners. Issued quarterly in alignment with SEC Form D releases, with weekly updates as EDGAR filings and geographic matches become available. Weekly updates are not yet active.",
        lead="Curated for our Investor Members and Ecosystem Partners. The Investor Digest is issued quarterly to align with the SEC’s Form D releases, with weekly updates as new EDGAR filings and geographic matches become available.",
        source_health="partial" if data["unmatched"] else "healthy",items=[],capital=data)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--date",type=date.fromisoformat,required=True)
    p.add_argument("--output",type=Path,required=True,help="Reviewed issue JSON destination; refuses overwrite")
    a=p.parse_args()
    if a.output.exists():
        raise SystemExit("Refusing to overwrite existing issue")
    issue=prepare(a.data,a.date)
    a.output.write_text(json.dumps(issue,indent=2,ensure_ascii=False)+"\n")
    print(a.output)

if __name__=="__main__":
    main()
