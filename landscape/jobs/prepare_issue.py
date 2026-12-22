"""Prepare a reviewed employment issue from a private collector snapshot.

Only selected listing metadata is exported. Never copy a raw collector
snapshot into the public Git repository.
"""
import argparse
from datetime import date
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from employment_view import validate_employment

def issue_from_snapshot(snapshot):
    # Whitelist fields; no full descriptions, private diagnostics or internal notes.
    coverage=[{k:s[k] for k in ("id","name","url","status","count")} for s in snapshot["coverage"]]
    postings=[]
    withheld=0
    for job in snapshot["jobs"]:
        if not job.get("locality") or job["locality"].startswith("Review"):
            withheld+=1
            continue
        fields={k:job.get(k,"") for k in ("id","title","employer","location","locality","posted","salary","job_type")}
        fields["sources"]=[{k:s[k] for k in ("id","name","url")} for s in job["sources"]]
        postings.append(fields)
    data={"collected_at":snapshot["collected_at"],"coverage":coverage,"postings":postings,"withheld_location_review":withheld}
    validate_employment(data)
    count=sum(not j["locality"].startswith("Review") for j in postings)
    boards=sum(s["status"] in ("partial","imported") for s in coverage)
    if not boards or not postings:
        raise ValueError("No collected postings; do not publish a failed collection")
    return {
        "report_type":"employment",
        "title":"Aggregated Regional Employment Opportunities",
        "summary":f"An aggregated report of job opportunities posted on regional job boards. Preliminary baseline: {count} deduplicated Region 2 job postings across {boards} collected sources, with source coverage and a searchable listing inventory.",
        "lead":"This briefing tracks advertised employment opportunities across the GO Virginia Region 2 footprint. It is a preliminary view of observed postings, not a comprehensive vacancy count. Source coverage will expand as more regional job boards are connected.",
        "items":[],
        "employment":data,
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot",type=Path)
    p.add_argument("publication_date",type=date.fromisoformat)
    p.add_argument("--replace",action="store_true",help="Explicitly replace an existing issue after review")
    args=p.parse_args()
    issue=issue_from_snapshot(json.loads(args.snapshot.read_text(encoding="utf-8")))
    path=Path(__file__).resolve().parents[1]/"issues"/f"{args.publication_date.isoformat()}-employment.json"
    with path.open("w" if args.replace else "x",encoding="utf-8") as f:
        f.write(json.dumps(issue,ensure_ascii=False,indent=2)+"\n")
    print(path)
    print("Review the whitelisted metadata, coverage and permission to publish before committing.")
if __name__=="__main__": main()
