"""Scan downloaded USPTO weekly grant / application XML files without organization allowlists.

Only document title, public names and city/state/country are retained. City matches
are proxies, not county geocodes. Input ZIPs must contain original weekly XML.
No live download is implied. Fails the entire import on malformed documents.
"""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

# Conservative city/place-name proxies; other Region 2 postal place names require
# a geographic crosswalk before inclusion. No institution names are used.
CITIES={x.casefold() for x in ("Roanoke","Salem","Blacksburg","Christiansburg","Radford","Lynchburg","Dublin","Pulaski","Floyd","Pearisburg","Pembroke","Narrows","Glen Lyn","New Castle","Fincastle","Troutville","Buchanan","Vinton","Rocky Mount","Boones Mill","Bedford","Forest","Rustburg","Altavista","Amherst","Madison Heights","Appomattox","Clifton Forge","Covington","Iron Gate")}
def t(node,path): return " ".join("".join(node.find(path).itertext()).split()) if node.find(path) is not None else ""
def documents(stream):
    # USPTO concatenates individual XML documents, each with an XML declaration.
    buf=[]
    for line in stream:
        if line.lstrip().startswith(b"<?xml") and buf:
            if b"".join(buf).strip(): yield ET.fromstring(b"".join(buf))
            buf=[]
        buf.append(line)
    if buf and b"".join(buf).strip(): yield ET.fromstring(b"".join(buf))
def role(node):
    addr=node.find("addressbook")
    if addr is None: return None
    city=t(addr,"address/city"); state=t(addr,"address/state"); country=t(addr,"address/country")
    name=t(addr,"orgname") or " ".join(v for v in [t(addr,"first-name"),t(addr,"last-name")] if v)
    if not name: return None
    return dict(name=name,city=city,state=state,country=country,local=state.upper()=="VA" and country.upper() in {"US","USA",""} and city.casefold() in CITIES)
def parse(root):
    kind={"us-patent-grant":"Granted patent","us-patent-application":"Published application"}.get(root.tag)
    if not kind: raise ValueError("Unexpected patent XML root: "+root.tag)
    b=root.find("us-bibliographic-data-grant" if kind=="Granted patent" else "us-bibliographic-data-application")
    if b is None: raise ValueError("Missing bibliographic data")
    doc=b.find("publication-reference/document-id")
    if doc is None: raise ValueError("Missing publication reference")
    number=t(doc,"doc-number"); country=t(doc,"country"); suffix=t(doc,"kind"); day=t(doc,"date")
    if country!="US" or not number or not suffix or not re.fullmatch(r"\d{8}",day): raise ValueError("Invalid US publication ID/date")
    day=date.fromisoformat(day[:4]+"-"+day[4:6]+"-"+day[6:]).isoformat()
    inventors=[x for x in (role(n) for n in b.findall(".//inventors/inventor")) if x]
    owners=[x for x in (role(n) for n in (b.findall(".//assignees/assignee") if kind=="Granted patent" else b.findall(".//us-applicants/us-applicant"))) if x]
    local_i=[x for x in inventors if x["local"]]; local_a=[x for x in owners if x["local"]]
    if not local_i and not local_a: return None
    gt="Regional assignee and inventor" if local_a and local_i and kind=="Granted patent" else "Regional assignee" if local_a and kind=="Granted patent" else "Regional applicant and inventor" if local_a and local_i else "Regional applicant" if local_a else "Regional inventor"
    ident=country+number+suffix
    cities=lambda people:", ".join(sorted({x["city"]+", "+x["state"] for x in people if x["city"] and x["state"]}))
    return dict(id=ident,date=day,title=t(b,"invention-title") or "Title unavailable",organization="; ".join(x["name"] for x in owners) or "Assignee / applicant not captured",kind=kind,sector=t(b,"classifications-ipcr/classification-ipcr/text") or "Unclassified",inventors="; ".join(x["name"] for x in inventors) or "Inventors not captured",url="https://patents.google.com/patent/"+ident,geography="City/state proxy; "+("local assignee/applicant: "+cities(local_a)+"; " if local_a else "")+("local inventor: "+cities(local_i) if local_i else ""),geo_type=gt)
def scan(paths):
    rows={}; total=0; files=[]
    for path in paths:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                names=[n for n in z.namelist() if n.lower().endswith(".xml")]
                if not names: raise ValueError("No XML in "+path.name)
                for name in names:
                    with z.open(name) as f:
                        for doc in documents(f):
                            total+=1; r=parse(doc)
                            if r: rows[r["id"]]=r
        else:
            with path.open("rb") as f:
                for doc in documents(f):
                    total+=1; r=parse(doc)
                    if r: rows[r["id"]]=r
        files.append(path.name)
    if not total: raise ValueError("No documents scanned")
    return {"files":files,"national_documents_scanned":total,"regional_city_proxy_records":len(rows),"patents":sorted(rows.values(),key=lambda r:(r["date"],r["id"]),reverse=True)}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("files",nargs="+",type=Path);p.add_argument("--output",required=True,type=Path)
    a=p.parse_args(); result=scan(a.files);a.output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
