"""Collect candidate links for editorial review. Output stays outside the site."""
import csv
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
KEY = os.environ.get("BRAVE_SEARCH_API_KEY")
if not KEY:
    raise SystemExit("Set BRAVE_SEARCH_API_KEY before collecting.")

with (ROOT / "sources.csv").open(newline="") as file:
    sources = list(csv.DictReader(file))
searches = [
    (source["name"], f'site:{source["domain"]} {source["scope"]}', "warm")
    for source in sources if source["status"] == "active"
]
searches.extend(("Open web", line, "cold") for line in
                (ROOT / "queries.txt").read_text().splitlines() if line.strip())

candidates = {}
checks = []
for source, query, method in searches:
    params = urlencode({"q": query, "freshness": "pw", "count": 10})
    request = Request(f"https://api.search.brave.com/res/v1/web/search?{params}",
                      headers={"Accept": "application/json", "X-Subscription-Token": KEY})
    try:
        with urlopen(request, timeout=20) as response:
            results = json.load(response).get("web", {}).get("results", [])
    except (HTTPError, URLError, TimeoutError, ValueError) as error:
        checks.append({"source": source, "query": query, "error": str(error)})
        continue
    checks.append({"source": source, "query": query, "results": len(results)})
    for result in results:
        parts = urlsplit(result["url"])
        if parts.scheme not in ("https", "http") or not parts.hostname:
            continue
        url = urlunsplit((parts.scheme, parts.netloc.lower(), parts.path or "/", parts.query, ""))
        candidate = candidates.setdefault(url, {"url": url, "title": result["title"], "found_by": []})
        candidate["found_by"].append({"source": source, "method": method})
print(json.dumps({"checks": checks, "candidates": list(candidates.values())}, indent=2))
if not any("results" in check for check in checks):
    raise SystemExit("All searches failed.")
