"""Build a weekly regional SBIR/STTR snapshot from the public SBA bulk CSV.
No personal contact details, street addresses or raw national files are published.
"""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
import re
import tempfile
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from zoneinfo import ZoneInfo
from capital.geocode import inputs, parse, submit
from capital.form_d import REGION2
from diagnostics import emit, failure, retry, DiagnosticError

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "sbir/latest.json"
URL = "https://data.www.sbir.gov/mod_awarddatapublic_no_abstract/award_data_no_abstract.csv"
PORTAL = "https://www.sbir.gov/awards/"
ZCTA_URL = "https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt"
MATCH_VERSION = 2
INSTITUTIONS = {
    "virginia tech": "Virginia Tech",
    "virginia polytechnic institute and state university": "Virginia Tech",
    "virginia polytechnic institute & state university": "Virginia Tech",
    "radford university": "Radford University",
    "liberty university": "Liberty University",
    "university of lynchburg": "University of Lynchburg",
    "roanoke college": "Roanoke College",
    "carilion clinic": "Carilion Clinic",
    "virginia tech carilion research institute": "Fralin Biomedical Research Institute",
    "fralin biomedical research institute at vtc": "Fralin Biomedical Research Institute",
    "fralin biomedical research institute": "Fralin Biomedical Research Institute",
}
def name_key(value):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.casefold()).split())

def key(value):
    return re.sub(r"[^a-z0-9]", "", value.casefold())

def institution(value):
    return next((v for k,v in INSTITUTIONS.items() if name_key(k)==name_key(value)), "")

def minus_months(day, months):
    import calendar
    year, month = divmod(day.year*12+day.month-1-months,12)
    return date(year,month+1,min(day.day,calendar.monthrange(year,month+1)[1]))

def parse_date(value):
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S", "%m/%d/%Y %H:%M:%S"):
        try: return datetime.strptime(value.strip(),fmt).date()
        except ValueError: pass
    return None

def amount(value):
    try:
        n=Decimal(value.replace("$","").replace(",","").strip())
        return int(n*100) if n.is_finite() and n>=0 else None
    except (InvalidOperation,ValueError,OverflowError):
        return None

def period_key(day, fy=""):
    return f"{day.year} Q{(day.month-1)//3+1}" if day else "FY "+fy+" (undated)"

def normalized_rows(path, day, audit=None):
    start = minus_months(day,24)
    # FY-only records are deliberately not assigned invented calendar dates.
    first_fy=start.year+(start.month>=10)
    last_fy=day.year+(day.month>=10)
    with path.open(encoding="utf-8-sig", errors="strict", newline="") as f:
        reader=csv.DictReader(f)
        fields={key(x) for x in (reader.fieldnames or [])}
        required={"company","awardtitle","agency","phase","program","proposalawarddate","awardyear","awardamount","city","state","address1","zip"}
        if not required<=fields or not fields.intersection({"agencytrackingnumber","contract"}):
            raise DiagnosticError("SBA_SCHEMA_MISSING_FIELDS")
        if not fields.intersection({"piname","principalinvestigator","principalinvestigatorname"}):
            raise DiagnosticError("SBA_SCHEMA_MISSING_PI")
        if not fields.intersection({"researchinstitution","researchinstitutionname","riname","researchinstitutionsttronly"}):
            raise DiagnosticError("SBA_SCHEMA_MISSING_INSTITUTION")
        seen=0
        for raw in reader:
            seen+=1
            r={key(k):(v or "").strip() for k,v in raw.items() if k is not None}
            def get(*names): return next((r.get(n,"") for n in names if r.get(n)), "")
            state=get("state").upper()
            partner= get("researchinstitution","researchinstitutionname","riname","researchinstitutionsttronly")
            local_partner=institution(partner)
            if state=="VIRGINIA": state="VA"
            program=get("program").upper()
            if program not in {"SBIR","STTR"}: continue
            if program!="STTR": local_partner=""
            awarded=parse_date(get("proposalawarddate"))
            fy=get("awardyear")
            if awarded and not start<=awarded<=day: continue
            if not awarded and (not fy.isdigit() or not first_fy<=int(fy)<=last_fy): continue
            if audit is not None:
                bucket=period_key(awarded,fy)
                audit.setdefault(bucket,{"national":0,"virginia":0})["national"]+=1
                if state=="VA": audit[bucket]["virginia"]+=1
            if state!="VA" and not local_partner: continue
            company=get("company"); title=get("awardtitle"); agency=get("agency")
            if not company or not title or not agency: continue
            phase=get("phase")
            phase={"1":"Phase I","2":"Phase II","I":"Phase I","II":"Phase II","PHASE I":"Phase I","PHASE II":"Phase II","PHASE 1":"Phase I","PHASE 2":"Phase II"}.get(phase.upper(),phase or "Unspecified")
            tracking=get("agencytrackingnumber"); contract=get("contract","contractgrant")
            # Prefer the agency tracking identifier; phase prevents merging distinct phases.
            identity=[agency, get("branch"), program,phase, tracking or contract or "|".join([company,title,fy, str(awarded or "")])]
            aid=hashlib.sha256("|".join(map(name_key,identity)).encode()).hexdigest()[:24]
            uei=get("uei","uniqueentityidentifier")
            duns=get("duns")
            row=dict(id=aid,company=company,company_key=("uei:"+uei if uei else "duns:"+duns if duns else "name:"+name_key(company)+"|"+state),
                     title=title,agency=agency,branch=get("branch"),program=program,phase=phase,tracking=tracking,contract=contract,
                     date=awarded.isoformat() if awarded else "", fiscal_year=fy,amount_cents=amount(get("awardamount")),
                     pi=get("piname","principalinvestigator","principalinvestigatorname"),institution=partner,regional_institution=local_partner,
                     city=get("city"),state=state,website=get("companywebsite","companyurl"),keywords=get("researchkeywords","researchareakeywords"),
                     street=get("address1"),zip=get("zip"))
            yield row
        if not seen: raise ValueError("Empty SBA bulk CSV")

def zcta_map(raw):
    """2020 ZCTA land intersections. ZIP is a proxy, not an address match."""
    groups=defaultdict(set)
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")),delimiter="|")
    required={"GEOID_ZCTA5_20","GEOID_COUNTY_20","AREALAND_PART"}
    if not required<=set(reader.fieldnames or []): raise ValueError("Unexpected Census ZCTA relationship schema")
    for r in reader:
        z=r["GEOID_ZCTA5_20"]; county=r["GEOID_COUNTY_20"]
        if re.fullmatch(r"\d{5}",z) and re.fullmatch(r"\d{5}",county) and int(r["AREALAND_PART"])>0:
            groups[z].add(county)
    if not groups: raise ValueError("Empty Census ZCTA crosswalk")
    return groups

def get_zcta():
    with urlopen(Request(ZCTA_URL,headers={"User-Agent":"RBIA Landscape Reports navigator@rbtc.tech"}),timeout=90) as r:
        return zcta_map(r.read())

def regionalize(rows, geocoder=submit, zctas=None):
    rows=list(rows)
    va=[dict(r,accession=r["id"],zip=(re.match(r"^([0-9]{5})(?:-?[0-9]{4})?$",r["zip"]).group(1) if re.match(r"^([0-9]{5})(?:-?[0-9]{4})?$",r["zip"]) else r["zip"])) for r in rows if r["state"]=="VA"]
    addr, by_id=inputs(va)
    exact={}
    if by_id:
        if len(by_id)>10000: raise DiagnosticError("CENSUS_BATCH_LIMIT",count=len(by_id))
        try:
            exact,_=parse(retry("census-geocoder",lambda:geocoder(addr)),by_id)
            emit("source","census-geocoder","success","GEOCODE_OK",count=len(by_id),matched=len(exact))
        except Exception as exc:
            failure("census-geocoder",exc,count=len(by_id)); raise
    out={}; conflicting=set(); counts=Counter(); periods={}
    for r in rows:
        fips=exact.get(r["id"],"")
        receiver=fips in REGION2
        method="exact" if fips else "unresolved"
        if r["state"]=="VA" and not fips and zctas:
            z=re.match(r"^(\d{5})(?:-?\d{4})?$",r["zip"])
            counties=zctas.get(z.group(1),set()) if z else set()
            if counties and counties<=REGION2:
                receiver=True; method="zcta_proxy"
            elif counties and all(c.startswith("51") for c in counties) and not counties & REGION2:
                method="zcta_outside"
        if r["state"]=="VA":
            counts[method]+=1
            k=period_key(parse_date(r["date"]),r["fiscal_year"])
            periods.setdefault(k,Counter())[method]+=1
        partner=bool(r["regional_institution"])
        if not receiver and not partner: continue
        clean={k:v for k,v in r.items() if k not in {"street","zip"}}
        clean.update(county_fips=fips if receiver else "",recipient_region2=receiver,partner_region2=partner,
                     region_method=method if receiver or r["state"]=="VA" else "external")
        old=out.get(r["id"])
        if old and old!=clean: conflicting.add(r["id"])
        out[r["id"]]=clean
    for aid in conflicting: out.pop(aid,None)
    return sorted(out.values(),key=lambda r:(r["date"],r["id"]),reverse=True),dict(
        va_candidates=len(va),va_geocoded=counts["exact"],va_unresolved=counts["unresolved"],
        va_zcta_region=counts["zcta_proxy"],va_zcta_outside=counts["zcta_outside"],
        coverage_by_period={k:dict(v) for k,v in periods.items()},conflicting_ids=len(conflicting))

def empty(day):
    return dict(as_of=day.isoformat(), last_success="", checked="", status="not_run", rows=[], coverage={}, etag="", modified="", baseline=False, new_ids=[], changed_ids=[], week="")

def read_state(day):
    return json.loads(STATE.read_text()) if STATE.exists() else empty(day)

def download(path, old):
    headers={"User-Agent":"RBIA Landscape Reports navigator@rbtc.tech"}
    if old.get("etag"): headers["If-None-Match"]=old["etag"]
    if old.get("modified"): headers["If-Modified-Since"]=old["modified"]
    try:
        with urlopen(Request(URL,headers=headers),timeout=180) as response, path.open("wb") as f:
            while True:
                chunk=response.read(1024*1024)
                if not chunk: break
                f.write(chunk)
            return response.headers.get("ETag",""),response.headers.get("Last-Modified","")
    except HTTPError as e:
        if e.code==304 and old["last_success"]: return None
        raise

def week_of(day): return (day-timedelta(days=day.weekday())).isoformat()

def refresh(old, rows, coverage, day, headers):
    prior={r["id"]:r for r in old["rows"]}
    week=week_of(day)
    baseline=not old["last_success"] or (old.get("week")==week and old.get("baseline"))
    new=set(old.get("new_ids",[])) if old.get("week")==week else set()
    changed=set(old.get("changed_ids",[])) if old.get("week")==week else set()
    for r in rows:
        previous=prior.get(r["id"])
        r["first_seen"]=previous["first_seen"] if previous else day.isoformat()
        if not baseline and not previous: new.add(r["id"])
        if previous and any(r.get(k)!=previous.get(k) for k in r if k!="first_seen"): changed.add(r["id"])
    ids={r["id"] for r in rows}
    return dict(as_of=day.isoformat(),last_success=day.isoformat(),checked=day.isoformat(),status="collected",rows=rows,coverage=coverage,etag=headers[0],modified=headers[1],baseline=baseline,new_ids=sorted(new&ids),changed_ids=sorted((changed-new)&ids),week=week)

def write(state, day):
    from sbir_view import digest
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2)+"\n")
    issue=digest(state,day)
    path=ROOT/"issues"/(week_of(day)+"-sbir.json")
    path.write_text(json.dumps(issue,ensure_ascii=False,indent=2)+"\n")
    print(f"{state['status']}: {len(state['rows'])} retained regional awards; {path.name}")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",type=Path,help="Use official no-abstract bulk CSV instead of HTTP")
    p.add_argument("--as-of",type=date.fromisoformat)
    p.add_argument("--force",action="store_true",help="Force bulk redownload and reclassification")
    p.add_argument("--bootstrap",action="store_true",help="Create an explicitly uncollected initial edition")
    a=p.parse_args()
    day=a.as_of or datetime.now(ZoneInfo("America/New_York")).date()
    old=read_state(day)
    if a.bootstrap:
        if old["last_success"]: p.error("Will not replace collected data")
        write(empty(day),day); return
    t0=time.monotonic()
    emit("source","sba","started","COLLECTION_START",as_of=day.isoformat())
    try:
        with tempfile.TemporaryDirectory() as t:
            path=a.csv or Path(t)/"awards.csv"
            headers=("","") if a.csv else retry("sba",lambda:download(path,{} if a.force or old.get("coverage",{}).get("match_version")!=MATCH_VERSION or old.get("coverage",{}).get("zcta_status")!="collected" else old))
            if headers is None:
                start=minus_months(day,24).isoformat()
                retained=[r for r in old["rows"] if (r["date"]>=start if r["date"] else int(r["fiscal_year"])>=date.fromisoformat(start).year+(date.fromisoformat(start).month>=10))]
                state=refresh(old, [{k:v for k,v in r.items() if k!="first_seen"} for r in retained],old["coverage"],day,(old["etag"],old["modified"]))
                state.update(status="unchanged",last_success=day.isoformat())
            else:
                audit={}
                zctas=None
                try:
                    zctas=retry("census-zcta",get_zcta)
                    zcta_status="collected"
                    emit("source","census-zcta","success","CROSSWALK_OK",count=len(zctas))
                except Exception as exc:
                    failure("census-zcta",exc)
                    print("ZCTA reference unavailable; see diagnostics")
                    zcta_status="failed"
                rows,coverage=regionalize(normalized_rows(path,day,audit),zctas=zctas)
                coverage.update(geocoded_at=day.isoformat(),match_version=MATCH_VERSION,zcta_status=zcta_status,
                                zcta_checked=day.isoformat(),source_period_counts=audit)
                reclassifying=old.get("coverage",{}).get("match_version")!=MATCH_VERSION
                state=refresh(old,rows,coverage,day,headers)
                if reclassifying:
                    state.update(baseline=True,new_ids=[],changed_ids=[])
    except Exception as exc:
        # Retain last good data, not a made-up empty result. Private error only in run log.
        failure("sba",exc,retained=len(old["rows"]),last_success=old.get("last_success",""),duration_ms=int((time.monotonic()-t0)*1000))
        print(f"Collection failed: {type(exc).__name__}; see diagnostics")
        state=dict(old,status="failed",checked=day.isoformat(),as_of=day.isoformat(),week=week_of(day))
        if old.get("week")!=week_of(day): state.update(new_ids=[],changed_ids=[],baseline=False)
    if state["status"]!="failed":
        emit("source","sba","unchanged" if state["status"]=="unchanged" else "success","SBA_SNAPSHOT_OK",regional=len(state["rows"]),statewide=state.get("coverage",{}).get("va_candidates",0),matched=state.get("coverage",{}).get("va_geocoded",0),last_success=state.get("last_success",""),duration_ms=int((time.monotonic()-t0)*1000))
    from sbir_spending import refresh as refresh_spending
    state["spending"]=refresh_spending(old.get("spending"),day,minus_months(day,24),REGION2)
    write(state,day)

if __name__=="__main__": main()
