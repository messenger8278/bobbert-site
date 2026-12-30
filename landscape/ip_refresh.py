"""Conservative weekly refresh entry point. Retains last successful source data."""
import argparse,json,os,time
from datetime import date,timedelta,datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from ip_collect import atomic_json,collect,STATE
from ip_odp import refresh
from ip_prepare import make_issue,ROOT
from diagnostics import emit, failure

def read(path):
    return json.loads(path.read_text()) if path.exists() else {}

def run(as_of,cache,history=None,days=42):
    research=collect(as_of,read(STATE));atomic_json(STATE,research)
    path=ROOT/"ip/weekly.json"; old=read(path)
    start=(date.fromisoformat(as_of)-timedelta(days=days)).isoformat()
    t=time.monotonic()
    emit("source","uspto","started","COLLECTION_START",start=start,end=as_of)
    try:
        key=os.environ.get("USPTO_API_KEY")
        if not key:
            new={**old,"status":"permission_required","checked":as_of,"patents":old.get("patents",[])}
            emit("source","uspto","blocked","CREDENTIAL_REQUIRED",retained=len(new["patents"]),last_success=old.get("last_success",""),duration_ms=int((time.monotonic()-t)*1000))
        else:
            new=refresh(start,as_of,cache,key)
            # Preserve previous weeks outside overlapping refreshed interval.
            new["patents"]=[r for r in old.get("patents",[]) if r["date"]<start]+new["patents"]
            new.update(status="collected",checked=as_of,last_success=as_of)
            emit("source","uspto","success","COLLECTION_OK",regional=len(new["patents"]),national=new.get("national_documents_scanned",0),last_success=as_of,duration_ms=int((time.monotonic()-t)*1000))
    except Exception as exc:
        failure("uspto",exc,start=start,end=as_of,retained=len(old.get("patents",[])),last_success=old.get("last_success",""),duration_ms=int((time.monotonic()-t)*1000))
        print(f"USPTO: {type(exc).__name__}; retained previous snapshot")
        new={**old,"status":"failed","checked":as_of,"patents":old.get("patents",[])}
    atomic_json(path,new)
    history_path=ROOT/"ip/history.json"
    if history:
        historical=read(history)
        if not historical.get("patentsview") or not historical.get("patents"): raise ValueError("Invalid history snapshot")
        atomic_json(history_path,historical)
    historical=read(history_path)
    bulk={**historical,"patents":historical.get("patents",[])+new["patents"],"weekly_import":{k:v for k,v in new.items() if k!="patents"}}
    issue=make_issue(as_of,bulk)
    atomic_json(ROOT/"issues"/(as_of+"-ip.json"),issue)
    return all(s["status"]=="collected" for s in research.values()) and new["status"] in {"collected","permission_required"}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--date",default=datetime.now(ZoneInfo("America/New_York")).date().isoformat());p.add_argument("--cache",type=Path,default=Path.home()/".cache/rbia-ip");p.add_argument("--history",type=Path);p.add_argument("--days",type=int,default=42);p.add_argument("--publish-partial",action="store_true",help="Prepare retained data for publication; separately check individual source outcomes.");a=p.parse_args()
    if a.days<7: p.error("Use at least 7 days of overlap")
    ok=run(a.date,a.cache,a.history,a.days)
    raise SystemExit(0 if ok or a.publish_partial else 1)
