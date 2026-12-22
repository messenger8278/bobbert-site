"""Build a reviewed weekly issue from a verified Mapper snapshot (public fields only)."""
import argparse
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TYPES = {"llc": "LLC", "corp": "Corporation", "bt": "Business trust", "gp": "General partnership", "lp": "Limited partnership", "psa": "Professional stock association"}

def make_issue(snapshot, report_day):
    end = report_day - timedelta(days=1)
    start = report_day - timedelta(days=7)
    previous = start - timedelta(days=7)
    if not date.fromisoformat(snapshot["start"]) <= previous or date.fromisoformat(snapshot["asOf"]) < end:
        raise ValueError("Snapshot does not cover both full reporting weeks")
    def rows(a, b):
        return [r for r in snapshot["records"] if a.isoformat() <= r["incorporation_date"] <= b.isoformat()]
    records = rows(start,end)
    prior = len(rows(previous,start-timedelta(days=1)))
    counts = Counter(r["office_fips"] for r in records)
    types = Counter(TYPES.get(r["entity_type"], r["entity_type"].upper()) for r in records)
    localities = {k: v.title() for k,v in snapshot["localities"].items()}
    total = len(records)
    change = (total-prior)/prior*100 if prior else None
    comparison = f"{change:+.1f}% versus {prior} registrations the preceding week" if change is not None else f"{prior} registrations the preceding week"
    leader = max(counts,key=counts.get) if counts else None
    leading = f"{localities[leader]} led with {counts[leader]} registrations." if leader else "No verified registrations this week."
    span = f"{start:%B} {start.day}–{end.day}, {end.year}" if start.month==end.month else f"{start:%B} {start.day}–{end:%B} {end.day}, {end.year}"
    summary = f"{total} verified Region 2 registrations for {span}; {comparison}. {leading}"
    return {"title":"Region 2 Business Formation Briefing", "report_type":"formations", "summary":summary, "lead":summary,
        "formations":{"start":start.isoformat(),"end":end.isoformat(),"snapshot":snapshot["asOf"],"previous_count":prior,"localities":localities,
        "records":[{"name":r["name"],"date":r["incorporation_date"],"type":TYPES.get(r["entity_type"],r["entity_type"].upper()),"locality":r["office_fips"]} for r in sorted(records,key=lambda r:(r["name"].casefold(),r["incorporation_date"]))]},
        "items":[{"id":"region-2-weekly-formation-"+report_day.isoformat(),"category":"Regional activity","title":"Weekly formation activity",
        "summary": f"Entity types: {', '.join(f'{v} {k}' for k,v in types.most_common())}. These are legal registrations, not confirmed operating businesses, employment gains, or business closures.",
        "organization_note":"RBTC/RBIA actively monitors business formation and exits from the region. While we do not contact all new business we do look for those whose profile matches the benefits provided by a tech council.  For questions about any activity within our ecosystem, please reach out to our ecosystem navigator.",
        "sources":[{"name":"Virginia SCC business entity records","url":"https://cis.scc.virginia.gov/"},{"name":"Membership Mapper (sign-in required)","url":"https://membership.bobbert.com/?layer=formations"}]}]}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot",type=Path)
    p.add_argument("dates",nargs="+",type=date.fromisoformat)
    args=p.parse_args()
    snapshot=json.loads(args.snapshot.read_text())
    for day in args.dates:
        path=ROOT/"issues"/f"{day.isoformat()}.json"
        if path.exists(): raise SystemExit(f"Will not overwrite existing issue {path}")
        path.write_text(json.dumps(make_issue(snapshot,day),ensure_ascii=False,indent=2)+"\n")
