"""Match public SEC filing addresses to counties using Census batch geographies."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from datetime import datetime, timezone
from uuid import uuid4

URL = "https://geocoding.geo.census.gov/geocoder/geographies/addressbatch"
DOCS = "https://geocoding.geo.census.gov/geocoder/Geocoding_Services_API.html"

def inputs(rows):
    by_address, accessions = {}, {}
    for r in rows:
        addr = tuple(" ".join(r[k].strip().upper().split()) for k in ("street","city","state","zip"))
        if not addr[0] or not addr[1]:
            continue
        identifier = by_address.setdefault(addr, str(len(by_address)+1))
        accessions.setdefault(identifier, []).append(r["accession"])
    csv_text = io.StringIO(newline="")
    writer = csv.writer(csv_text)
    for address, identifier in by_address.items():
        writer.writerow([identifier, *address])
    return csv_text.getvalue().encode("utf-8"), accessions

def parse(raw, accessions):
    exact, statuses, seen = {}, {}, set()
    for row in csv.reader(io.StringIO(raw.decode("utf-8-sig"))):
        if not row:
            continue
        if len(row)<3 or row[0] not in accessions or row[0] in seen:
            raise ValueError("Unexpected Census batch response row")
        identifier = row[0]
        seen.add(identifier)
        status = row[2].strip()
        if status == "Match" and len(row)>=10 and row[3].strip()=="Exact" and row[8]=="51" and re.fullmatch(r"\d{3}",row[9]):
            statuses[identifier]="exact"
            for a in accessions[identifier]:
                exact[a] = row[8]+row[9]
        else:
            statuses[identifier]=status + (" / "+row[3] if len(row)>3 and row[3] else "")
    if seen != set(accessions):
        raise ValueError("Incomplete Census response; no county results saved")
    return exact, statuses

def submit(data):
    boundary = uuid4().hex
    parts = []
    for key, value in (("benchmark","Public_AR_Current"),("vintage","Current_Current")):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"addressFile\"; filename=\"addresses.csv\"\r\nContent-Type: text/csv\r\n\r\n".encode()+data+b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    request = Request(URL,data=b"".join(parts),headers={"Content-Type":f"multipart/form-data; boundary={boundary}","User-Agent":"RBIA Landscape Reports navigator@rbtc.tech"})
    with urlopen(request,timeout=300) as response:
        return response.read()

def run(root, offline):
    root = root.resolve()
    repo = Path(__file__).resolve().parents[2]
    if root == repo or repo in root.parents:
        raise ValueError("Use private data folder outside the public repository")
    rows = [json.loads(line) for line in (root/"filings.jsonl").open()]
    data, accessions = inputs(rows)
    if not accessions or len(accessions)>10000 or len(data)>5_000_000:
        raise ValueError("Batch outside Census limits")
    digest = hashlib.sha256(data).hexdigest()
    response_path = root/f"census-{digest}.csv"
    if not response_path.exists():
        if offline:
            raise ValueError("No cached Census response for these addresses")
        print(f"Submitting {len(accessions)} distinct public filing addresses to Census...",flush=True)
        response = submit(data)
        exact,statuses = parse(response,accessions)
        response_path.write_bytes(response)
    else:
        exact,statuses = parse(response_path.read_bytes(),accessions)
    with (root/"counties.csv").open("w",newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["accession","county_fips"])
        writer.writerows(sorted(exact.items()))
    from collections import Counter
    from form_d import REGION2
    summary = dict(source=URL,documentation=DOCS,benchmark="Public_AR_Current",vintage="Current_Current",
        response_recorded_at=datetime.fromtimestamp(response_path.stat().st_mtime,timezone.utc).isoformat(),
        total_filings=len(rows),unique_addresses=len(accessions),address_statuses=dict(Counter(statuses.values())),
        exact_filing_matches=len(exact),unmatched_filings=len(rows)-len(exact),region2_filings=sum(c in REGION2 for c in exact.values()),
        county_counts=dict(Counter(exact.values())))
    (root/"geocode-audit.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps({k:v for k,v in summary.items() if k!="county_counts"},indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--offline",action="store_true")
    p.add_argument("--submit",action="store_true",help="Authorize submitting public filing addresses to the US Census service")
    a=p.parse_args()
    if a.offline == a.submit:
        p.error("Select --submit or --offline")
    run(a.output,a.offline)
