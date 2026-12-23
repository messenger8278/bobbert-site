"""Rank observed offerings once per linked Form D amendment chain."""
from collections import defaultdict
from datetime import date, timedelta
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

def quarter_bounds(quarter):
    m=re.fullmatch(r"(\d{4})Q([1-4])",quarter)
    if not m: raise ValueError("Invalid reporting quarter")
    year,q=int(m[1]),int(m[2])
    start=date(year,3*q-2,1)
    end=(date(year+1,1,1) if q==4 else date(year,3*q+1,1))-timedelta(days=1)
    return start.isoformat(),end.isoformat()

def rank(rows, county, terms, limit=100, quarter=None):
    """For a quarterly digest rank positive reported changes using historical chains as baselines."""
    if quarter:
        start,end=quarter_bounds(quarter)
        rows=[r for r in rows if r["filed"]<=end]
    else:
        start,end="0001-01-01","9999-12-31"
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
            unresolved += int(r["form"]=="D/A" and start<=r["filed"]<=end)
            continue
        groups[key].append(r)
    listings=[]
    ambiguous=0
    unknown_prior=0
    no_positive_change=0
    for key,chain in groups.items():
        # A terminal filing is not referenced by another filing in the chain.
        # Do not silently resolve conflicting branches.
        referenced={normalize(r["previous"]) for r in chain if r["form"]=="D/A"}
        terminal=[r for r in chain if normalize(r["accession"]) not in referenced]
        if len(terminal)!=1:
            ambiguous+=int(any(start<=r["filed"]<=end for r in chain))
            continue
        r=terminal[0]
        if not start<=r["filed"]<=end or r["category"]!="other_issuer":
            continue
        # A unique terminal implies a single linked path. Follow predecessors to
        # the latest observation before the reporting quarter, not another
        # same-day amendment or an arbitrary filing for this issuer.
        prior=r
        while prior["filed"]>=start and prior["form"]=="D/A":
            prior=idx[normalize(prior["previous"])]
        baseline=prior["amount_sold"] if prior["filed"]<start else 0
        if baseline is None or r["amount_sold"] is None:
            unknown_prior+=1
            continue
        increase=r["amount_sold"]-baseline
        if increase<=0:
            no_positive_change+=1
            continue
        if not r["cik"].isdigit() or not re.fullmatch(r"\d{10}-\d{2}-\d{6}",r["accession"]):
            raise ValueError("Malformed SEC identifier")
        c=county.get(r["accession"],"")
        t=terms.get(r["accession"],{})
        listings.append(dict(issuer=r["entity"],sector=r["sector"],city=r["city"].strip(),county=c,
             initial_date=idx[key]["filed"],filed=r["filed"],sold=r["amount_sold"],quarter_increase=increase,prior_sold=baseline,offered=r["offering_amount"],
             form=r["form"],securities=t.get("securities",[]),investors=t.get("investors"),
             url=f'https://www.sec.gov/Archives/edgar/data/{int(r["cik"])}/{normalize(r["accession"])}/{r["accession"]}-index.htm'))
    listings.sort(key=lambda r:(-r["quarter_increase"],r["issuer"].casefold(),r["url"]))
    regional=[r for r in listings if r["county"] in REGION2]
    return dict(va=listings[:limit],region=regional[:limit],va_eligible=len(listings),region_eligible=len(regional),
                unresolved_amendments=unresolved,ambiguous_chains=ambiguous,unknown_prior=unknown_prior,no_positive_change=no_positive_change,quarter=quarter,limit=limit)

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
