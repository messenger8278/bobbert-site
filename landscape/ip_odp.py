"""USPTO bulk product downloader. Requires USPTO_API_KEY in environment.
Never commit raw downloads or credentials. Use the metadata catalog and exact
weekly file dates; reruns cache verified-size downloads. Live validation required.
"""
import argparse, json, os, shutil
from datetime import date
from pathlib import Path
from urllib.parse import urlencode, quote, urlsplit
from urllib.request import Request,urlopen
from ip_bulk_import import scan
from ip_collect import atomic_json
from diagnostics import emit, retry, DiagnosticError

BASE="https://api.uspto.gov/api/v1/datasets/products"
PRODUCTS=("PTBLXML","APPXML")

def request(url,key):
    if urlsplit(url).hostname!="api.uspto.gov": raise ValueError("Unexpected API host")
    # unredirected header prevents key forwarding to download redirect destination
    req=Request(url,headers={"Accept":"application/json","User-Agent":"RBIA Landscape Reports"})
    req.add_unredirected_header("X-API-KEY",key)
    return retry("uspto",lambda: urlopen(req,timeout=120))

def catalog(product,key,start,end):
    offset=0; files={}
    for _ in range(1000):
        url=BASE+"/"+product+"?"+urlencode({"includeFiles":"true","fileDataFromDate":start,"fileDataToDate":end,"offset":offset,"limit":100})
        with request(url,key) as f: d=json.load(f)
        bags=d["bulkDataProductBag"]
        if len(bags)!=1 or bags[0]["productIdentifier"].upper()!=product: raise ValueError("Unexpected product catalog")
        b=bags[0]["productFileBag"];rows=b["fileDataBag"]
        emit("page","uspto","success","USPTO_CATALOG_PAGE",offset=offset,received=len(rows),expected=int(b["count"]),start=start,end=end)
        if not rows: break
        before=len(files)
        for r in rows:
            n=r["fileName"]
            if Path(n).name!=n: raise ValueError("Unsafe filename")
            files[n]=r
        if len(files)==before: raise DiagnosticError("USPTO_REPEATED_CATALOG_PAGE",offset=offset,received=len(rows))
        offset+=len(rows)
        if offset>=int(b["count"]): break
    else: raise ValueError("Catalog pagination exhausted")
    return [r for r in files.values() if r["fileName"].lower().endswith(".zip") and r.get("fileDataFromDate","")[:10]<=end and r.get("fileDataToDate","")[:10]>=start]

def download(product,r,key,cache):
    folder=cache/product;folder.mkdir(parents=True,exist_ok=True)
    p=folder/r["fileName"]; size=int(r["fileSize"])
    if p.exists() and p.stat().st_size==size: return p
    tmp=p.with_suffix(".part")
    url=BASE+"/files/"+product+"/"+quote(p.name,safe="")
    with request(url,key) as f,tmp.open("wb") as out: shutil.copyfileobj(f,out,1024*1024)
    if tmp.stat().st_size!=size: raise DiagnosticError("USPTO_FILE_SIZE_MISMATCH",expected=size,received=tmp.stat().st_size)
    tmp.replace(p);return p

def refresh(start,end,cache,key,previous=None):
    previous=previous or {}
    files=[]; snapshots=[]
    # Complete metadata for requested interval required before replacing prior snapshot.
    for product in PRODUCTS:
        rows=catalog(product,key,start,end)
        if not rows: raise ValueError("No weekly files returned for "+product)
        for r in rows:
            files.append(download(product,r,key,cache))
            snapshots.append({"product":product,"name":r["fileName"],"from":r["fileDataFromDate"][:10],"through":r["fileDataToDate"][:10]})
    result=scan(files);result["catalog"]=snapshots
    result["requested_start"]=start;result["requested_end"]=end
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--start",required=True);p.add_argument("--end",required=True);p.add_argument("--cache",required=True,type=Path);p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    key=os.getenv("USPTO_API_KEY")
    if not key: raise SystemExit("Set USPTO_API_KEY securely in your environment")
    result=refresh(a.start,a.end,a.cache,key)
    atomic_json(a.output,result)
