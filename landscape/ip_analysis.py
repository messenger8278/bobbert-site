"""Deterministic, evidence-linked IP digest analytics and limited entity correlation."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parent

def quarter(v): return f"{v[:4]} Q{(int(v[5:7])-1)//3+1}"
def norm(name):
    return " ".join(re.findall(r"[a-z0-9]+",name.casefold()))
def known(name):
    n=norm(name)
    return bool(n and not any(x in n for x in ("not captured","not listed","unavailable","unknown","not identified")))
def org_key(name): return hashlib.sha256(norm(name).encode()).hexdigest()[:16]
def profile(d, root=ROOT):
    groups={}
    def add(name,tag,day,title,url):
        if not known(name): return
        k=org_key(name)
        group=groups.setdefault(k,{"id":k,"organization":name,"events":[]})
        event={"kind":tag,"date":day,"title":title,"url":url}
        if event not in group["events"]: group["events"].append(event)
    for r in d["projects"]: add(r["organization"],r["kind"],r["date"],r["title"],r["url"])
    for r in d["patents"]:
        for name in r["organization"].split(";"): add(name.strip(),r["kind"],r["date"],r["title"],r["url"])
    # Exact normalized public organization names only; no fuzzy automatic joining.
    for path in (root/"issues").glob("*.json"):
        i=json.loads(path.read_text())
        if i.get("report_type")=="formations":
            for r in i.get("formations",{}).get("records",[]):
                if org_key(r["name"]) in groups and r["date"]<=d["as_of"]:
                    add(r["name"],"Business formation",r["date"],"Virginia formation record","/landscape-reports/"+path.stem+"/")
        elif i.get("report_type")=="capital":
            for r in i.get("capital",{}).get("transactions",{}).get("region",[]):
                if org_key(r["issuer"]) in groups and r["filed"]<=d["as_of"]:
                    add(r["issuer"],"Reported capital activity",r["filed"],"SEC offering record",r["url"])
        elif i.get("report_type")=="employment":
            for r in i.get("employment",{}).get("postings",[]):
                name=r.get("company") or r.get("employer") or ""
                # Only use a dated posting; do not imply hiring completed.
                day=r.get("date") or r.get("posted") or ""
                if known(name) and org_key(name) in groups and re.fullmatch(r"\d{4}-\d{2}-\d{2}",day) and day<=d["as_of"]:
                    add(name,"Advertised employment",day,r.get("title","Job posting"),"/landscape-reports/"+path.stem+"/")
    for g in groups.values(): g["events"].sort(key=lambda e:(e["date"],e["kind"]),reverse=True)
    return sorted((g for g in groups.values() if len(g["events"])>1),key=lambda g:(len({e["kind"] for e in g["events"]}),g["events"][0]["date"]),reverse=True)

def summarize(d):
    now=quarter(d["as_of"]); p=d["projects"]; patents=d["patents"]
    stats=Counter()
    trend=defaultdict(Counter)
    for r in patents:
        q=quarter(r["date"]); trend[q][r["kind"]]+=1
        if q==now: stats[r["kind"]]+=1
    for r in p:
        if quarter(r["date"])==now: stats[r["kind"]]+=1
    recent=[r for r in p if quarter(r["date"])==now]
    orgs={norm(r["organization"]) for r in recent if known(r["organization"])}
    orgs.update(norm(n) for r in patents if quarter(r["date"])==now for n in r["organization"].split(";") if known(n))
    return {"quarter":now,"grants":stats["Granted patent"],"applications":stats["Published application"],
            "research":stats["Research award"],"commercialization":stats["Research commercialization"]+stats["Commercialization program"]+stats["SBIR/STTR award"]+stats["Federal award evidence"],
            "organizations":len(orgs),"signals":len(recent),"trend":[{"period":q,"grants":v["Granted patent"],"applications":v["Published application"]} for q,v in sorted(trend.items())]}

def engagement(d):
    # Refer only to observed, named public developments. No ranking of prospects,
    # legal representation claims, prescriptive investment recommendations or invented need.
    projects=d["projects"]
    chosen=[]
    seen=set()
    for r in projects:
        if r["kind"] not in {"Research award","Research commercialization","Commercialization program","SBIR/STTR award","Federal award evidence"}: continue
        key=norm(r["organization"])
        if key in seen: continue
        seen.add(key);chosen.append(r)
        if len(chosen)>=4: break
    out=[]
    for r in chosen:
        if r["kind"]=="Commercialization program":
            ecosystem="Coordinate a proof-of-concept information session with the program owner; offer relevant commercialization resources through the established application process."
            business="Assess whether the public program supports a relevant partnership or pilot; use the published program contact channel."
            legal="Offer general education on invention disclosure, licensing and research agreements through the program's established channels."
        elif r["kind"] in {"Research award","Research commercialization"}:
            ecosystem="Confirm the project's stage with the organization and offer a voluntary introduction to commercialization, customer discovery or technical resources."
            business="Review the public project description for potential research collaboration or pilot alignment; contact the institution through established partnership channels."
            legal="Consider general educational resources on innovation disclosure, collaboration agreements and licensing; verify context and representation before any outreach."
        else:
            ecosystem="Check award milestones and offer relevant prototype, validation, manufacturing or commercialization resources; coordinate introductions only with consent."
            business="Review the award scope for a potential supplier, validation or pilot collaboration; verify the relationship and project status."
            legal="Consider general education about IP ownership, licensing, government-award terms and commercialization agreements. Verify award details and applicable professional obligations."
        out.append(dict(id=r["id"],name=r["organization"],title=r["title"],date=r["date"],url=r["url"],ecosystem=ecosystem,business=business,legal=legal))
    return out
