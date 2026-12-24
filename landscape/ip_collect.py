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

ROOT=Path(__file__).resolve().parent
STATE=ROOT/"ip/research.json"
NIH="https://api.reporter.nih.gov/v2/projects/search"
NSF="https://api.nsf.gov/services/v1/awards.json"

def request(url, payload=None):
    req=Request(url,data=json.dumps(payload).encode() if payload is not None else None,
                headers={"Accept":"application/json","Content-Type":"application/json","User-Agent":"RBIA Landscape Reports navigator@rbtc.tech"})
    with urlopen(req,timeout=90) as r: result=json.load(r)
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
    out={};offset=0; total=None
    while True:
        j=fetch(NIH,{"criteria":{"org_states":["VA"],"award_notice_date":{"from_date":start,"to_date":end},"exclude_subprojects":True},"offset":offset,"limit":500})
        rows=j["results"]; n=int(j["meta"]["total"])
        if total is None: total=n
        if n!=total or offset+len(rows)>total: raise ValueError("NIH pagination changed")
        if not rows and offset<total: raise ValueError("NIH incomplete pagination")
        for r in rows:
            org=r["organization"]; city=org.get("org_city"); match=region(city,org.get("org_state"),org.get("org_fips"))
            if not match: continue
            when=day(r["award_notice_date"])
            if not start<=when<=end: continue
            aid=str(r["appl_id"])
            out[aid]=project("nih:"+aid,when,org["org_name"],city,match,r["project_title"],r.get("abstract_text"),r.get("award_amount"),"https://reporter.nih.gov/project-details/"+aid,"NIH RePORTER",str(r.get("project_num") or aid))
        offset+=len(rows)
        if offset>=total: break
    return list(out.values()),total

def nsf(start,end,fetch=request):
    out={};seen=set(); offset=1; scanned=0
    # NSF dateStart/dateEnd filter award start dates. Do not reinterpret them as announcement dates.
    params={"awardeeStateCode":"VA","dateStart":date.fromisoformat(start).strftime("%m/%d/%Y"),"dateEnd":date.fromisoformat(end).strftime("%m/%d/%Y"),"printFields":"id,title,awardeeName,awardeeCity,awardeeStateCode,startDate,estimatedTotalAmt,abstractText,awardeeZipCode"}
    for _ in range(1000):
        j=fetch(NSF+"?"+urlencode({**params,"offset":offset}))
        rows=j["response"]["award"]
        if rows is None: rows=[]
        if not isinstance(rows,list): raise ValueError("Invalid NSF page")
        if not rows: break
        for r in rows:
            aid=str(r["id"])
            if aid in seen: raise ValueError("NSF repeated award/page")
            seen.add(aid);scanned+=1
            when=day(r["startDate"])
            if not start<=when<=end: continue
            city=r.get("awardeeCity"); match=region(city,r.get("awardeeStateCode"))
            if match: out[aid]=project("nsf:"+aid,when,r["awardeeName"],city,match,r["title"],r.get("abstractText"),r.get("estimatedTotalAmt"),"https://www.nsf.gov/awardsearch/showAward?AWD_ID="+aid,"NSF Award Search",aid)
        offset+=len(rows)
    else: raise ValueError("NSF pagination limit exceeded")
    return list(out.values()),scanned

def collect(as_of,old,adapters=None):
    adapters=adapters or {"nih":nih,"nsf":nsf}
    start=(date.fromisoformat(as_of)-timedelta(days=365)).isoformat()
    result={}
    for key,adapter in adapters.items():
        previous=old.get(key,{})
        try:
            records,scanned=adapter(start,as_of)
            if not isinstance(records,list) or scanned<len(records): raise ValueError("Invalid coverage")
            result[key]=dict(status="collected",checked=as_of,last_success=as_of,start=start,end=as_of,scanned=scanned,records=records)
        except Exception as exc:
            # Do not print API response bodies or secrets. Preserve last good results.
            print(f"{key}: {type(exc).__name__}; retained previous snapshot")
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
