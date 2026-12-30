"""Incremental research data collection; never replace a good snapshot on failed collection.
Run locally or in Actions with public API access. Keep raw national files outside git.
"""
import argparse, json, time, re
from datetime import date, timedelta, datetime
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
from ip_bulk_import import CITIES
from capital.form_d import REGION2
from diagnostics import emit, failure, retry, DiagnosticError

ROOT=Path(__file__).resolve().parent
STATE=ROOT/"ip/research.json"
NIH="https://api.reporter.nih.gov/v2/projects/search"
NSF="https://api.nsf.gov/services/v1/awards.json"

def request(url, payload=None):
    req=Request(url,data=json.dumps(payload).encode() if payload is not None else None,
                headers={"Accept":"application/json","Content-Type":"application/json","User-Agent":"RBIA Landscape Reports navigator@rbtc.tech"})
    def fetch():
        with urlopen(req,timeout=90) as r: return json.load(r)
    result=retry("nih" if payload is not None else "nsf",fetch)
    time.sleep(1.05)
    return result

def day(v):
    for fmt in ("%Y-%m-%d","%m/%d/%Y","%Y-%m-%dT%H:%M:%S","%Y-%m-%dT%H:%M:%S.%f"):
        try: return datetime.strptime(str(v),fmt).date().isoformat()
        except ValueError: pass
    raise ValueError("Invalid source date")

def region(city,state,fips=""):
    if str(state).upper()!="VA": return ""
    f=str(fips or "").split(".")[0]
    if len(f)==3: f="51"+f
    if len(f)==5 and f.isdigit(): return "county FIPS" if f in REGION2 else ""
    return "city proxy" if str(city or "").casefold().strip() in CITIES else ""

def money(v):
    if v in (None,""): return "Amount unavailable"
    return f'${float(v):,.0f} reported award amount'

def project(id,when,org,city,match,title,desc,amount,url,source,award_id):
    if not org or not title or not id: raise ValueError("Incomplete project")
    return dict(id=id,date=when,organization=org,location=f"{city}, VA ({match})",kind="Research award",stage="Research",title=title,description=desc or "No abstract supplied.",amount=money(amount),services=["IP strategy","Research agreements","Technology licensing"],url=url,source=source,award_id=award_id)

def nih(start, end, fetch=request):
    out={};offset=0; total=None; seen=set()
    while True:
        j=fetch(NIH,{"criteria":{"org_states":["VA"],"award_notice_date":{"from_date":start,"to_date":end},"exclude_subprojects":True},"offset":offset,"limit":500})
        rows=j["results"]; n=int(j["meta"]["total"])
        emit("page","nih","success","NIH_PAGE",offset=offset,received=len(rows),expected=n,start=start,end=end)
        if total is None: total=n
        if n!=total or offset+len(rows)>total: raise DiagnosticError("NIH_PAGINATION_CHANGED",offset=offset,expected=total,received=len(rows))
        if not rows and offset<total: raise DiagnosticError("NIH_INCOMPLETE_PAGE",offset=offset,expected=total)
        for r in rows:
            aid=str(r["appl_id"] or "")
            if not aid or aid in seen: raise DiagnosticError("NIH_DUPLICATE_OR_MISSING_ID",offset=offset,unique=len(seen),expected=total)
            seen.add(aid)
            org=r["organization"]; city=org.get("org_city"); match=region(city,org.get("org_state"),org.get("org_fips"))
            if not match: continue
            when=day(r["award_notice_date"])
            if not start<=when<=end: continue
            aid=str(r["appl_id"])
            out[aid]=project("nih:"+aid,when,org["org_name"],city,match,r["project_title"],r.get("abstract_text"),r.get("award_amount"),"https://reporter.nih.gov/project-details/"+aid,"NIH RePORTER",str(r.get("project_num") or aid))
        offset+=len(rows)
        if offset>=total: break
    return list(out.values()),total

class NSFIntegrityError(DiagnosticError):
    """Fixed, public-safe diagnostic for an incomplete NSF response."""

def nsf(start,end,fetch=request):
    """Fetch complete, non-overlapping award start-date windows.

    NSF uses zero-based offsets and unstable ordering for tied start dates.
    Never walk offset pages: request a whole window in one response and
    recursively split it if the returned count exceeds the page capacity.
    """
    first,last=date.fromisoformat(start),date.fromisoformat(end)
    if first>last: raise NSFIntegrityError("NSF_REVERSED_RANGE")
    params={"awardeeStateCode":"VA","printFields":"id,title,awardeeName,awardeeCity,awardeeStateCode,startDate,estimatedTotalAmt,abstractText,awardeeZipCode","rpp":250,"offset":0}
    def window(lo,hi):
        query={**params,"startDateStart":lo.strftime("%m/%d/%Y"),"startDateEnd":hi.strftime("%m/%d/%Y")}
        d=fetch(NSF+"?"+urlencode(query))["response"]
        # Metadata must confirm that a zero result is real, not an error or a missing page.
        rows=d["award"]; meta=d["metadata"]; total=int(meta["totalCount"])
        if not isinstance(rows,list) or total<0 or int(meta["offset"])!=0 or len(rows)>total:
            raise NSFIntegrityError("NSF_INVALID_METADATA")
        emit("page","nsf","success","NSF_WINDOW",start=lo.isoformat(),end=hi.isoformat(),received=len(rows),expected=total,offset=0,page_size=250)
        if d.get("notification") or d.get("notifications"):
            raise NSFIntegrityError("NSF_SERVICE_NOTICE")
        if len(rows)<total:
            if lo==hi: raise NSFIntegrityError("NSF_DAY_OVER_CAPACITY",expected=total,received=len(rows),start=lo.isoformat(),end=hi.isoformat())
            mid=lo+(hi-lo)//2
            left=window(lo,mid); right=window(mid+timedelta(days=1),hi)
            if len(left)+len(right)!=total:
                raise NSFIntegrityError("NSF_COUNT_MISMATCH",expected=total,received=len(left)+len(right),start=lo.isoformat(),end=hi.isoformat())
            return left+right
        # Every result must respect this window and state — do not silently drop
        # off-window records caused by an incorrect API filter.
        ids=set()
        for r in rows:
            aid=str(r["id"] or "")
            when=date.fromisoformat(day(r["startDate"]))
            if not aid or aid in ids: raise NSFIntegrityError("NSF_DUPLICATE_OR_MISSING_ID",expected=total,unique=len(ids),start=lo.isoformat(),end=hi.isoformat())
            if not lo<=when<=hi or str(r.get("awardeeStateCode","")).upper()!="VA":
                raise NSFIntegrityError("NSF_OUT_OF_SCOPE")
            ids.add(aid)
        return rows
    rows=window(first,last)
    out={};seen=set()
    for r in rows:
        aid=str(r["id"])
        if aid in seen: raise NSFIntegrityError("NSF_DUPLICATE_WINDOWS")
        seen.add(aid)
        when=day(r["startDate"]); city=r.get("awardeeCity"); match=region(city,r.get("awardeeStateCode"))
        if match: out[aid]=project("nsf:"+aid,when,r["awardeeName"],city,match,r["title"],r.get("abstractText"),r.get("estimatedTotalAmt"),"https://www.nsf.gov/awardsearch/showAward?AWD_ID="+aid,"NSF Award Search",aid)
    return list(out.values()),len(rows)

def collect(as_of,old,adapters=None):
    adapters=adapters or {"nih":nih,"nsf":nsf}
    start=(date.fromisoformat(as_of)-timedelta(days=365)).isoformat()
    result={}
    for key,adapter in adapters.items():
        previous=old.get(key,{})
        t=time.monotonic()
        emit("source",key,"started","COLLECTION_START",start=start,end=as_of)
        try:
            records,scanned=adapter(start,as_of)
            if not isinstance(records,list) or scanned<len(records): raise ValueError("Invalid coverage")
            result[key]=dict(status="collected",checked=as_of,last_success=as_of,start=start,end=as_of,scanned=scanned,records=records)
            emit("source",key,"success","COLLECTION_OK",start=start,end=as_of,statewide=scanned,regional=len(records),last_success=as_of,duration_ms=int((time.monotonic()-t)*1000))
        except Exception as exc:
            # Do not print API response bodies or secrets. Preserve last good results.
            detail=str(exc) if isinstance(exc,NSFIntegrityError) else type(exc).__name__
            failure(key,exc,start=start,end=as_of,retained=len(previous.get("records",[])),last_success=previous.get("last_success",""),duration_ms=int((time.monotonic()-t)*1000))
            print(f"{key}: {detail}; retained previous snapshot")
            result[key]={**previous,"status":"failed","checked":as_of,"records":previous.get("records",[])}
    return result

def atomic_json(path,data):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n");tmp.replace(path)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--date",default=datetime.now(ZoneInfo("America/New_York")).date().isoformat());a=p.parse_args()
    old=json.loads(STATE.read_text()) if STATE.exists() else {}
    d=collect(a.date,old);atomic_json(STATE,d)
    if any(v["status"]!="collected" for v in d.values()): raise SystemExit(1)
