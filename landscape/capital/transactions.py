"""Rank observed offerings once per linked Form D amendment chain."""
from collections import defaultdict
import hashlib
import re
import zipfile
from form_d import REGION2, table, yes, money

SECURITY_FLAGS = {
    "ISEQUITYTYPE":"Equity", "ISDEBTTYPE":"Debt",
    "ISOPTIONTOACQUIRETYPE":"Options/warrants", "ISSECURITYTOBEACQUIREDTYPE":"Underlying security",
    "ISPOOLEDINVESTMENTFUNDTYPE":"Pooled fund interests",
    "ISTENANTINCOMMONTYPE":"Tenant-in-common", "ISMINERALPROPERTYTYPE":"Mineral property",
    "ISOTHERTYPE":"Other",
}
def normalize(a):
    return a.replace("-","").strip()

def rank(rows, county, terms, limit=100):
    """Only chains rooted in a captured initial notice; latest cumulative snapshot, never a sum."""
    idx={normalize(r["accession"]):r for r in rows}
    if len(idx)!=len(rows): raise ValueError("Duplicate normalized accession")
    groups=defaultdict(list)
    unresolved=0
    def root(r):
        seen=set()
        while r["form"]=="D/A":
            key=normalize(r["accession"])
            if key in seen: return None
            seen.add(key)
            prior=idx.get(normalize(r["previous"]))
            if not prior or prior["cik"]!=r["cik"] or prior["filed"]>r["filed"]: return None
            r=prior
        return normalize(r["accession"]) if r["form"]=="D" else None
    for r in rows:
        key=root(r)
        if key is None:
            unresolved += int(r["form"]=="D/A")
            continue
        groups[key].append(r)
    listings=[]
    ambiguous=0
    for key,chain in groups.items():
        # A terminal filing is not referenced by another filing in the chain.
        # Do not silently resolve conflicting branches.
        referenced={normalize(r["previous"]) for r in chain if r["form"]=="D/A"}
        terminal=[r for r in chain if normalize(r["accession"]) not in referenced]
        if len(terminal)!=1:
            ambiguous+=1
            continue
        r=terminal[0]
        if r["category"]!="other_issuer" or not r["amount_sold"] or r["amount_sold"]<=0:
            continue
        if not r["cik"].isdigit() or not re.fullmatch(r"\d{10}-\d{2}-\d{6}",r["accession"]):
            raise ValueError("Malformed SEC identifier")
        c=county.get(r["accession"],"")
        t=terms.get(r["accession"],{})
        listings.append(dict(issuer=r["entity"],sector=r["sector"],city=r["city"].strip(),county=c,
             initial_date=idx[key]["filed"],filed=r["filed"],sold=r["amount_sold"],offered=r["offering_amount"],
             form=r["form"],securities=t.get("securities",[]),investors=t.get("investors"),
             url=f'https://www.sec.gov/Archives/edgar/data/{int(r["cik"])}/{normalize(r["accession"])}/{r["accession"]}-index.htm'))
    listings.sort(key=lambda r:(-r["sold"],r["issuer"].casefold(),r["url"]))
    regional=[r for r in listings if r["county"] in REGION2]
    return dict(va=listings[:limit],region=regional[:limit],va_eligible=len(listings),region_eligible=len(regional),
                unresolved_amendments=unresolved,ambiguous_chains=ambiguous,limit=limit)

def load_terms(root, manifest, wanted):
    terms={}
    for a in manifest:
        p=root/"archives"/(a["quarter"]+".zip")
        if hashlib.sha256(p.read_bytes()).hexdigest()!=a["sha256"]:
            raise ValueError(f"Archive digest mismatch: {a['quarter']}")
        with zipfile.ZipFile(p) as z:
            for r in table(z,"OFFERING",{"ACCESSIONNUMBER"}|set(SECURITY_FLAGS)|{"TOTALNUMBERALREADYINVESTED"}):
                key=r["ACCESSIONNUMBER"]
                if key not in wanted: continue
                item=dict(securities=[label for flag,label in SECURITY_FLAGS.items() if yes(r.get(flag,""))],
                          investors=money(r["TOTALNUMBERALREADYINVESTED"]))
                if key in terms and terms[key]!=item: raise ValueError("Conflicting terms for accession")
                terms[key]=item
    if set(terms)!=wanted:
        raise ValueError("Missing offering terms for audit accessions")
    return terms
