"""Small, public-safe JSONL diagnostics for deterministic Landscape pipelines.

No raw request/response bodies, exception messages, command lines, credentials,
environment values, names, addresses, or absolute paths are included. Use
explicit numeric counts, ISO dates, controlled codes and source identifiers.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import time
import traceback
from urllib.error import HTTPError, URLError

VERSION=1
TOKEN=re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
DATE=re.compile(r"^\d{4}-\d{2}-\d{2}$")
COUNTS={"count","expected","received","unique","offset","page","page_size","regional","statewide","national","retained","attempt","http_status","bytes","duration_ms","exit_code","files","unresolved","matched","duplicates","run_attempt","run_id","deploy_run_id"}
DATES={"start","end","as_of","last_success"}
STATUS={"started","success","failed","retry","blocked","skipped","unchanged","partial","cancelled"}
SAFE_FRAMES={"ip_collect.py","ip_refresh.py","ip_odp.py","ip_bulk_import.py","ip_prepare.py","sbir_collect.py","sbir_spending.py","geocode.py","diagnostics.py"}

class DiagnosticError(ValueError):
    def __init__(self, code, **facts):
        super().__init__(code)
        self.code=code
        self.facts=facts

def safe_token(value,default="unknown"):
    return value if isinstance(value,str) and TOKEN.fullmatch(value) else default

def facts_only(facts):
    return {k:v for k,v in facts.items() if
            (k in COUNTS and type(v) is int and 0<=v<=10**15)
            or (k in DATES and isinstance(v,str) and DATE.fullmatch(v))}

def emit(kind,source,status,code,**facts):
    path=os.environ.get("LANDSCAPE_DIAGNOSTICS_FILE")
    if not path: return
    ev={"schema":VERSION,"time":datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "report":safe_token(os.environ.get("LANDSCAPE_DIAGNOSTICS_REPORT","local")),
        "kind":safe_token(kind),"source":safe_token(source),
        "status":status if status in STATUS else "failed","code":safe_token(code),
        "facts":facts_only(facts)}
    for k,env in [("run_id","GITHUB_RUN_ID"),("run_attempt","GITHUB_RUN_ATTEMPT")]:
        v=os.environ.get(env,"")
        if v.isdigit(): ev[k]=int(v)
    revision=os.environ.get("LANDSCAPE_DIAGNOSTICS_REVISION","")
    if re.fullmatch(r"[0-9a-f]{40}",revision): ev["revision"]=revision
    try:
        with Path(path).open("a",encoding="utf-8") as f: f.write(json.dumps(ev,separators=(",",":"),ensure_ascii=True)+"\n")
    except OSError:
        # Diagnostic failure must be visible but must not destroy good source data.
        print("DIAGNOSTICS_WRITE_FAILED",flush=True)
    return ev

def error_code(exc):
    if isinstance(exc,DiagnosticError): return safe_token(exc.code,"VALIDATION_FAILED")
    if isinstance(exc,HTTPError): return "HTTP_ERROR"
    if isinstance(exc,(URLError,TimeoutError,ConnectionError)): return "NETWORK_ERROR"
    if isinstance(exc,(KeyError,TypeError,IndexError,json.JSONDecodeError)): return "SCHEMA_ERROR"
    if isinstance(exc,ValueError): return "VALIDATION_FAILED"
    if isinstance(exc,OSError): return "IO_ERROR"
    return "UNEXPECTED_ERROR"

def failure(source,exc,**facts):
    if isinstance(exc,DiagnosticError): facts={**facts,**exc.facts}
    if isinstance(exc,HTTPError): facts["http_status"]=exc.code
    ev=emit("source",source,"failed",error_code(exc),**facts)
    # Separate sanitized traceback; exclude arbitrary exception text and source code.
    frames=[]
    for fr in traceback.extract_tb(exc.__traceback__):
        name=Path(fr.filename).name
        if name in SAFE_FRAMES: frames.append({"file":name,"line":fr.lineno,"function":safe_token(fr.name)})
    path=os.environ.get("LANDSCAPE_DIAGNOSTICS_FILE")
    if path and ev and frames:
        try:
            with Path(path).open("a",encoding="utf-8") as f:
                f.write(json.dumps({**ev,"kind":"trace","frames":frames[-6:]},separators=(",",":"))+"\n")
        except OSError: print("DIAGNOSTICS_WRITE_FAILED",flush=True)

def retry(source,operation,*,attempts=3,sleep=time.sleep):
    """Retry only idempotent collection reads/searches, never writes or validation."""
    for attempt in range(1,attempts+1):
        try: return operation()
        except (HTTPError,URLError,TimeoutError,ConnectionError) as exc:
            transient=not isinstance(exc,HTTPError) or exc.code in {408,429,500,502,503,504}
            if not transient or attempt==attempts: raise
            delay=min(30,2**attempt)
            if isinstance(exc,HTTPError):
                wait=exc.headers.get("Retry-After","") if exc.headers else ""
                if wait.isdigit(): delay=min(60,max(delay,int(wait)))
            extra={"http_status":exc.code} if isinstance(exc,HTTPError) else {}
            emit("retry",source,"retry",error_code(exc),attempt=attempt,**extra)
            if isinstance(exc,HTTPError): exc.close()
            sleep(delay)

def run_stage(stage,command):
    emit("stage",stage,"started","STAGE_START")
    t=time.monotonic()
    try:
        env=os.environ.copy()
        # Unit tests exercise synthetic failures; never mix fixture events with real source logs.
        if stage.endswith("-tests") or stage=="build-validation": env.pop("LANDSCAPE_DIAGNOSTICS_FILE",None)
        code=subprocess.run(command,check=False,env=env).returncode
    except OSError as exc:
        failure(stage,exc)
        code=1
    emit("stage",stage,"success" if code==0 else "failed","STAGE_OK" if code==0 else "STAGE_EXIT_NONZERO",exit_code=abs(code),duration_ms=int((time.monotonic()-t)*1000))
    return code if code>=0 else 128-code

def read_events(path):
    events=[]
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try: events.append(json.loads(line))
            except (ValueError,TypeError): continue
    return events

def digest(events):
    """One terminal line per source/stage, one relevant page context and traceback."""
    terminal={}; detail={}; traces={}; retries={}
    for ev in events:
        k=ev["kind"]; source=ev["source"]
        if k in {"source","stage","run"}: terminal[(k,source)]=ev
        elif k=="page": detail[source]=ev
        elif k=="trace": traces[source]=ev.get("frames",[])
        elif k=="retry": retries[source]=retries.get(source,0)+1
    lines=["## Landscape diagnostic summary","", "Sanitized execution evidence; source health and deployment are separate.", ""]
    if events:
        first=events[0]
        lines.insert(2,"Report: `"+first.get("report","unknown")+"` · run: "+str(first.get("run_id","local"))+" · attempt: "+str(first.get("run_attempt",1))+" · source revision: `"+first.get("revision","not recorded")+"`")
    priority={"failed":0,"blocked":1,"cancelled":2,"partial":3}
    for (kind,source),ev in sorted(terminal.items(),key=lambda item:priority.get(item[1]["status"],4)):
        text=f"- **{kind}/{source}**: {ev['status']} · `{ev['code']}`"
        if ev["facts"]: text+=" · "+", ".join(f"{k}={v}" for k,v in ev["facts"].items())
        if source in retries: text+=f" · retries={retries[source]}"
        lines.append(text)
        if ev["status"]=="failed":
            if source in detail: lines.append("  - Last response: "+", ".join(f"{k}={v}" for k,v in detail[source]["facts"].items()))
            if source in traces: lines.append("  - Trace: "+" → ".join(f"`{f['file']}:{f['line']}:{f['function']}`" for f in traces[source]))
    if not terminal: lines.append("- No structured events recorded. Check checkout/setup and runner status.")
    lines.extend(["","Full JSONL diagnostics: run artifacts (90-day retention, subject to repository settings).",""])
    return "\n".join(lines)

def main():
    p=argparse.ArgumentParser(); subs=p.add_subparsers(dest="action",required=True)
    r=subs.add_parser("run"); r.add_argument("--stage",required=True); r.add_argument("command",nargs=argparse.REMAINDER)
    f=subs.add_parser("finish"); f.add_argument("--status",choices=["success","failure","cancelled","skipped"],required=True); f.add_argument("--cloudflare",choices=["success","failure","cancelled","skipped"])
    e=subs.add_parser("deployment"); e.add_argument("--run-id",type=int,required=True)
    a=p.parse_args()
    if a.action=="run":
        args=a.command[1:] if a.command[:1]==["--"] else a.command
        if not args: p.error("command required")
        # Local invocations deliberately opt in to a log file; child processes inherit it.
        if not os.environ.get("LANDSCAPE_DIAGNOSTICS_FILE"):
            folder=Path.home()/".cache/rbia-landscape/diagnostics";folder.mkdir(parents=True,exist_ok=True)
            path=folder/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")+"-"+str(os.getpid())+".jsonl")
            os.environ["LANDSCAPE_DIAGNOSTICS_FILE"]=str(path)
            for old in folder.glob("*.jsonl"):
                if re.fullmatch(r"\d{8}T\d{6}-\d+\.jsonl",old.name) and time.time()-old.stat().st_mtime>90*86400: old.unlink()
            print("Diagnostic log:",path,flush=True)
        raise SystemExit(run_stage(a.stage,args))
    if a.action=="deployment":
        emit("stage","deployment-dispatch","success","DEPLOYMENT_RUN_IDENTIFIED",deploy_run_id=a.run_id)
        return
    status={"failure":"failed","success":"success","cancelled":"cancelled","skipped":"skipped"}[a.status]
    if a.cloudflare: emit("stage","cloudflare",{"failure":"failed","success":"success","cancelled":"cancelled","skipped":"skipped"}[a.cloudflare],"CLOUDFLARE_ACTION_OUTCOME")
    emit("run","workflow",status,"WORKFLOW_OUTCOME")
    path=Path(os.environ["LANDSCAPE_DIAGNOSTICS_FILE"])
    out=digest(read_events(path))
    print(out)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as f: f.write(out+"\n")
if __name__=="__main__": main()
