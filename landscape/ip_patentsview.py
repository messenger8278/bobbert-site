"""Historical PatentsView bibliographic importer (official downloaded tables).
Stream TSVs; join by release-specific location IDs using county FIPS, not an
institution list. Preserve local inventor vs assignee roles. No network needed.
"""
import argparse,csv,io,json,zipfile,re
from collections import defaultdict,Counter
from pathlib import Path
from ip_collect import atomic_json
from capital.form_d import REGION2

def rows(folder,name,required):
    path=folder/(name+".tsv"); archive=folder/(name+".tsv.zip")
    def read(handle):
        rd=csv.DictReader(handle,delimiter="\t")
        if not set(required)<=set(rd.fieldnames or []): raise ValueError(f"{name}: required fields {required}; found {rd.fieldnames}")
        yield from rd
    if path.exists():
        with path.open(encoding="utf-8-sig",newline="") as f: yield from read(f)
    else:
        with zipfile.ZipFile(archive) as z:
            matches=[n for n in z.namelist() if Path(n).name==name+".tsv"]
            if len(matches)!=1: raise ValueError("Unexpected table archive "+name)
            with z.open(matches[0]) as raw,io.TextIOWrapper(raw,encoding="utf-8-sig",newline="") as f: yield from read(f)

def name(r,role):
    return r.get("disambig_"+role+"_organization") or " ".join(v for v in (r.get("disambig_"+role+"_name_first"),r.get("disambig_"+role+"_name_last")) if v)

def load(folder,prefix,start,end):
    pg=prefix=="pg"; idkey="pgpub_id" if pg else "patent_id"; datekey="published_date" if pg else "patent_date"; titlekey="application_title" if pg else "patent_title"
    tab=prefix+("_published_application" if pg else "_patent")
    places={}
    for r in rows(folder,prefix+"_location_disambiguated",("location_id","county_fips","state","city")):
        f=str(r["county_fips"]).split(".")[0].zfill(5)
        if r["state"].upper()=="VA": places[r["location_id"]]=(f,r["city"])
    local_i=defaultdict(set);local_a=defaultdict(set);va=set();local_names=defaultdict(set);assignees=defaultdict(set);inventors=defaultdict(set)
    # Enumerate local and state link IDs from each role independently; do not retain
    # all national names. Published application assignees are not necessarily applicants.
    for role,local in (("inventor",local_i),("assignee",local_a)):
        for r in rows(folder,prefix+"_"+role+"_disambiguated",(idkey,"location_id")):
            loc=places.get(r["location_id"])
            if not loc: continue
            ident=r[idkey];va.add(ident)
            if loc[0] in REGION2:
                local[ident].add(loc[1])
                if name(r,role): local_names[ident].add(name(r,role))
    regional=set(local_i)|set(local_a)
    # Recover only regional document names (all geographic roles) on second pass.
    for role,target in (("inventor",inventors),("assignee",assignees)):
        for r in rows(folder,prefix+"_"+role+"_disambiguated",(idkey,)):
            if r[idkey] in regional and name(r,role): target[r[idkey]].add(name(r,role))
    result=[];counts=defaultdict(Counter);national=0;dates=[];seen=set()
    from ip_analysis import quarter
    kind="Published application" if pg else "Granted patent"
    for r in rows(folder,tab,(idkey,datekey,titlekey)):
        ident=r[idkey]; day=r[datekey]
        if not start<=day<=end: continue
        if ident in seen: raise ValueError("Duplicate publication in official table")
        seen.add(ident);national+=1
        q=quarter(day); counts[q]["national"]+=1; dates.append(day)
        if ident in va: counts[q]["virginia"]+=1
        if ident not in regional: continue
        counts[q]["region2"]+=1
        gt="Regional assignee and inventor" if ident in local_i and ident in local_a else "Regional inventor" if ident in local_i else "Regional assignee"
        doc="US"+ident.removeprefix("US")+("A1" if pg and not re.search(r"[A-Z]\d$",ident) else "")
        result.append(dict(id=doc,date=day,title=r[titlekey] or "Title unavailable",organization="; ".join(sorted(assignees[ident])) or "Assignee not captured",kind=kind,sector="Unclassified",inventors="; ".join(sorted(inventors[ident])) or "Inventors not captured",url="https://patents.google.com/patent/"+doc,geography="PatentsView county FIPS; "+("local assignee: "+", ".join(sorted(local_a[ident]))+"; " if ident in local_a else "")+("local inventor: "+", ".join(sorted(local_i[ident])) if ident in local_i else ""),geo_type=gt))
    if not national: raise ValueError("No documents in requested historical interval")
    return result,{"kind":kind,"national_documents":national,"observed_from":min(dates),"observed_through":max(dates),"quarters":dict(counts)}

def import_tables(folder,start,end):
    grants,g=load(folder,"g",start,end);apps,a=load(folder,"pg",start,end)
    return {"files":["PatentsView grant and pre-grant bibliographic tables"],"national_documents_scanned":g["national_documents"]+a["national_documents"],"regional_county_fips_records":len(grants)+len(apps),"patents":grants+apps,"patentsview":{"requested_start":start,"requested_end":end,"coverage":[g,a],"match":"county FIPS (inventors and assignees; applicant-only records may be missed)"}}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("--start",required=True);p.add_argument("--end",required=True);p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    atomic_json(a.output,import_tables(a.folder,a.start,a.end))
