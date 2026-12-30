"""Independent USAspending cross-check. Keep obligations separate from SBA award amounts."""
from datetime import date
import json
import re
import time
from urllib.parse import quote
from urllib.request import Request, urlopen
from diagnostics import emit, failure, retry, DiagnosticError

API="https://api.usaspending.gov/api/v2/search/spending_by_award/"
BASE="https://www.usaspending.gov/award/"
# Individually verified USAspending award pages, 2026-12-24.
EXAMPLES=[
    dict(id="CONT_AWD_80NSSC26C0196_8000_-NONE-_-NONE-",award_id="80NSSC26C0196",company="ALBATROSS LLC",
         date="2026-09-30",agency="National Aeronautics and Space Administration",
         description="SBIR Phase I: LunaNet–RoboLink, 5G/NTN-enabled robotic manipulation and autonomous surface operations",
         amount_cents=22418500,source="Reviewed award page"),
    dict(id="CONT_AWD_80NSSC26C0351_8000_-NONE-_-NONE-",award_id="80NSSC26C0351",company="TECHNOLOGY IN BLACKSBURG, INC.",
         date="2026-09-30",agency="National Aeronautics and Space Administration",
         description="SBIR Phase I: Hybrid high-fidelity and data-driven prediction framework for open rotor aeroacoustics",
         amount_cents=22498300,source="Reviewed award page"),
]
PATTERN=re.compile(r"\b(?:SBIR|STTR)\b|small business innovation research|small business technology transfer",re.I)
FIELDS=["Award ID","Recipient Name","Description","Start Date","Award Amount","Awarding Agency","generated_internal_id"]
def post(payload):
    req=Request(API,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","User-Agent":"RBIA Landscape Reports navigator@rbtc.tech"})
    def fetch():
        with urlopen(req,timeout=90) as r: return json.load(r)
    return retry("usaspending",fetch)
def collect(day,start,counties,request=post):
    from sbir_collect import amount, parse_date
    rows={}
    # separate procurement and grant types; one keyword per query avoids relying on keyword OR behavior.
    for types in (["A","B","C","D"],["02","03","04","05"]):
        for term in ("SBIR","STTR","small business innovation research","small business technology transfer"):
            for page in range(1,51):
                payload=dict(filters=dict(keywords=[term],time_period=[dict(start_date=start.isoformat(),end_date=day.isoformat())],
                    recipient_locations=[dict(country="USA",state="VA",county=c[2:]) for c in sorted(counties)],award_type_codes=types),
                    fields=FIELDS,page=page,limit=100,sort="Award ID",order="asc",subawards=False)
                result=request(payload)
                emit("page","usaspending","success","USA_SPENDING_PAGE",page=page,received=len(result["results"]),start=start.isoformat(),end=day.isoformat())
                for rec in result["results"]:
                    description=rec.get("Description") or ""
                    when=parse_date(str(rec.get("Start Date") or ""))
                    aid=rec.get("generated_internal_id") or ""
                    if not aid or not when or not start<=when<=day or not PATTERN.search(description): continue
                    row=dict(id=aid,award_id=rec.get("Award ID") or "",company=rec.get("Recipient Name") or "",
                             date=when.isoformat(),agency=rec.get("Awarding Agency") or "",description=description,
                             amount_cents=amount(str(rec.get("Award Amount") or "0")) if rec.get("Award Amount") is not None else None,
                             source="USAspending keyword search")
                    rows[aid]=row
                if not result["page_metadata"]["hasNext"]: break
            else: raise DiagnosticError("USA_SPENDING_PAGE_LIMIT",page=50)
    return sorted(rows.values(),key=lambda r:(r["date"],r["id"]),reverse=True)
def initial(day,start):
    return dict(status="manual",checked="",last_success="",records=[r for r in EXAMPLES if start.isoformat()<=r["date"]<=day.isoformat()])
def refresh(old,day,start,counties,request=post):
    previous=old or initial(day,start)
    t=time.monotonic()
    emit("source","usaspending","started","COLLECTION_START",start=start.isoformat(),end=day.isoformat())
    try:
        found=collect(day,start,counties,request)
        # Keep separately verified award-page examples even if keyword search misses them.
        merged={r["id"]:r for r in initial(day,start)["records"]}
        merged.update({r["id"]:r for r in found})
        emit("source","usaspending","success","COLLECTION_OK",regional=len(merged),count=len(found),last_success=day.isoformat(),duration_ms=int((time.monotonic()-t)*1000))
        return dict(status="collected",checked=day.isoformat(),last_success=day.isoformat(),records=sorted(merged.values(),key=lambda r:(r["date"],r["id"]),reverse=True),
                    api_count=len(found),new_ids=sorted(set(merged)-{r["id"] for r in previous["records"]}) if previous.get("last_success") else [])
    except Exception as exc:
        failure("usaspending",exc,retained=len(previous["records"]),last_success=previous.get("last_success",""),duration_ms=int((time.monotonic()-t)*1000))
        print(f"USAspending cross-check failed: {type(exc).__name__}; see diagnostics")
        return dict(previous,status="failed",checked=day.isoformat(),records=[r for r in previous["records"] if start.isoformat()<=r["date"]<=day.isoformat()],new_ids=[])
def award_url(r): return BASE+quote(r["id"],safe="_-")
