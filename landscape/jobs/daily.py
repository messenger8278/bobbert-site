"""Run a daily collection into a new private, timestamped snapshot directory."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True,help="Private persistent history directory, outside the public repository")
    p.add_argument("--imports",type=Path,help="Approved provider export directory")
    args=p.parse_args()
    root=args.root.expanduser().resolve()
    repo=Path(__file__).resolve().parents[2]
    if root==repo or repo in root.parents:
        p.error("Keep private snapshots outside the public Git repository")
    now=datetime.now(timezone.utc)
    day=now.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    destination=root/day/now.strftime("%Y%m%dT%H%M%S%fZ")
    destination.mkdir(parents=True,exist_ok=False)
    cmd=[sys.executable,str(Path(__file__).with_name("collect.py")),"--out",str(destination)]
    if args.imports: cmd+=["--imports",str(args.imports.expanduser().resolve())]
    result=subprocess.run(cmd,check=False)
    print(f"Private snapshot: {destination}",flush=True)
    raise SystemExit(result.returncode)

if __name__=="__main__": main()
