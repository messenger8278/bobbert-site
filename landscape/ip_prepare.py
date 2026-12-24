"""Build a dated, reproducible IP demo from the approved award snapshot and reviewed evidence.
No network requests or invented patent counts. A future collector replaces reviewed evidence.
"""
from datetime import date, timedelta
import json
import re
from pathlib import Path
from urllib.parse import quote
ROOT = Path(__file__).resolve().parent

def make_issue(as_of, bulk=None):
    reviewed=json.loads((ROOT/"ip/reviewed.json").read_text())
    s=json.loads((ROOT/"sbir/latest.json").read_text())
    cutoff=(date.fromisoformat(as_of)-timedelta(days=365)).isoformat()
    recent=lambda r: cutoff <= r["date"] <= as_of
    projects=[r for r in reviewed["projects"] if recent(r)]
    seen=set()
    # Separate source types, avoiding double presentation of identical award identifiers.
    for r in s.get("spending",{}).get("records",[]):
        if not recent(r) or r["award_id"] in seen:
            continue
        seen.add(r["award_id"])
        desc=r["description"]
        title=desc.split(" -THE ",1)[0].split(" - THE ",1)[0].split(". ",1)[0]
        if len(title)>180: title=title[:177]+"…"
        match=re.search(r"\b(?:SBIR|STTR)\s+PHASE\s+(III|II|I)\b",desc[:180],re.I)
        phase="Phase "+match.group(1).upper() if match else "Award / contract"
        projects.append(dict(id=r["id"],date=r["date"],organization=r["company"],location="Regional recipient match (USAspending supplement)",kind="Federal award evidence",stage=phase,title=title,description=desc,services=["IP strategy","Government contracting","Technology licensing"],url="https://www.usaspending.gov/award/"+quote(r["id"],safe=""),source="USAspending · "+r.get("source","award evidence")+" · "+r["agency"],amount=f'${r["amount_cents"]/100:,.0f} reported obligation' if r.get("amount_cents") is not None else "Amount unavailable"))
    for r in s["rows"]:
        if not recent(r) or not r["recipient_region2"] or (r.get("contract") and r["contract"] in seen):
            continue
        if r.get("contract"): seen.add(r["contract"])
        projects.append(dict(id=r["id"],date=r["date"],organization=r["company"],location=r["city"]+", VA ("+("exact county match" if r["region_method"]=="exact" else "ZIP proxy")+")",kind="SBIR/STTR award",stage=r["phase"] or "Award",title=r["title"],description=f'{r["program"]} award recorded by {r["agency"]}.',services=["IP strategy","Government contracting","Technology licensing"],url="https://www.sbir.gov/awards/",source="SBA award inventory · "+str(r.get("contract") or r.get("tracking") or r["id"]),amount=f'${r["amount_cents"]/100:,.0f} recorded award amount' if r.get("amount_cents") is not None else "Amount unavailable",website=r.get("website","")))
    patents=sorted((r for r in reviewed["patents"] if recent(r)),key=lambda r:(r["date"],r["id"]),reverse=True)
    if bulk:
        def key(r): return r["id"].removesuffix("A1") if r["kind"]=="Published application" else re.sub(r"[A-Z][0-9]?$","",r["id"])
        merged={key(r):r for r in patents}
        merged.update({key(r):r for r in bulk["patents"] if recent(r)})
        patents=sorted(merged.values(),key=lambda r:(r["date"],r["id"]),reverse=True)
    projects.sort(key=lambda r:(r["date"],r["id"]),reverse=True)
    return {"report_type":"ip","title":"Translation and Commercialization Activity Digest","summary":"Latest business intelligence on regional intellectual property development, translation and commercialization activity.  Quarterly digest with weekly updates.","lead":"Latest business intelligence on regional intellectual property development, translation and commercialization activity.  Quarterly digest with weekly updates.\n\nDemo edition: This report uses real published records; coverage is partial and scheduled weekly updates are not yet active.","source_health":"partial","items":[],"ip":{"as_of":as_of,"cutoff":cutoff,"reviewed_on":reviewed["reviewed_on"],"sbir_checked":s["checked"],"spending_checked":s.get("spending",{}).get("checked",""),"projects":projects,"patents":patents,**({"bulk_import":{k:v for k,v in bulk.items() if k!="patents"}} if bulk else {})}}
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("date");p.add_argument("--patent-bulk",type=Path);a=p.parse_args()
    d=make_issue(a.date,json.loads(a.patent_bulk.read_text()) if a.patent_bulk else None)
    (ROOT/"issues"/(a.date+"-ip.json")).write_text(json.dumps(d,indent=2,ensure_ascii=False)+"\n")
