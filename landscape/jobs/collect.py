#!/usr/bin/env python3
"""Region 2 job-posting intake. Standard library only; no automatic publication."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
import os
import ssl
from pathlib import Path
import re
import time
import unicodedata
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parent
UA = "RBIA-Region2-Jobs/0.1"
# Explicit postal names are deliberately conservative; unrecognized locations go to review.
PLACES = {
    "Alleghany": ["Alleghany", "Clifton Forge", "Low Moor", "Selma", "Iron Gate"],
    "Amherst": ["Amherst", "Madison Heights", "Monroe"],
    "Appomattox": ["Appomattox", "Pamplin"],
    "Bedford": ["Bedford", "Forest", "Goode", "Moneta", "Thaxton"],
    "Botetourt": ["Botetourt", "Daleville", "Troutville", "Fincastle", "Buchanan", "Blue Ridge", "Cloverdale", "Eagle Rock"],
    "Campbell": ["Campbell", "Rustburg", "Altavista", "Brookneal", "Concord", "Evington"],
    "Craig": ["Craig", "New Castle"],
    "Floyd": ["Floyd", "Willis", "Copper Hill", "Check"],
    "Franklin": ["Franklin County", "Rocky Mount", "Boones Mill", "Ferrum", "Hardy", "Wirtz", "Penhook"],
    "Giles": ["Giles", "Pearisburg", "Narrows", "Pembroke", "Glen Lyn", "Rich Creek"],
    "Montgomery": ["Montgomery", "Blacksburg", "Christiansburg", "Riner", "Shawsville", "Elliston"],
    "Pulaski": ["Pulaski", "Dublin", "Fairlawn", "Draper"],
    "Roanoke (city/county unresolved)": ["Roanoke", "Roanoke County", "Vinton", "Hollins", "Cave Spring"],
    "Covington": ["Covington"], "Lynchburg": ["Lynchburg"], "Radford": ["Radford"], "Salem": ["Salem"]
}

def clean(s):
    return " ".join(str(s or "").split())

def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKC", clean(s)).casefold()).strip()

def employer_key(s):
    return re.sub(r"\s+(incorporated|inc|llc|corp|corporation|ltd)$", "", norm(s))

def location_key(location):
    # Normalize state spelling, not the town or county: distinct worksites stay distinct.
    return re.sub(r"\bvirginia\b", "va", norm(location))

def region(location):
    # Require explicit Virginia marker; employer address and remote-only do not count.
    if not re.search(r"\b(?:VA|Virginia)\b", location, re.I):
        return "Review – location unverified"
    if re.search(r"\b(?:NC|WV|MD|TN|PA|KY|DC|CA|FL|TX|NY)\b", location):
        return "Review – location ambiguous"
    matches = []
    for locality, aliases in PLACES.items():
        for name in aliases:
            if re.search(r"(?<!\w)" + re.escape(name) + r"(?:\s+County)?\s*,?\s+(?:VA|Virginia)\b", location, re.I):
                matches.append(locality)
                break
    return matches[0] if len(set(matches)) == 1 else "Review – location unverified"

def url_key(url):
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc.lower(), p.path.rstrip("/") or "/", p.query, ""))

class Node:
    def __init__(self, tag="", attrs=(), parent=None):
        self.tag, self.a, self.parent, self.children = tag, dict(attrs), parent, []
    def string(self):
        return clean(" ".join(c.string() if isinstance(c, Node) else c for c in self.children))
    def nodes(self, tag=None):
        for c in self.children:
            if isinstance(c, Node):
                if tag is None or c.tag == tag:
                    yield c
                yield from c.nodes(tag)

class DOM(HTMLParser):
    VOID = set("area base br col embed hr img input link meta param source track wbr".split())
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = self.current = Node()
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.current)
        self.current.children.append(n)
        if tag not in self.VOID: self.current = n
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID: self.handle_endtag(tag)
    def handle_endtag(self, tag):
        n = self.current
        while n.parent:
            if n.tag == tag:
                self.current = n.parent
                return
            n = n.parent
    def handle_data(self, data):
        self.current.children.append(data)

def walk_json(x):
    if isinstance(x, dict):
        yield x
        for v in x.values(): yield from walk_json(v)
    elif isinstance(x, list):
        for v in x: yield from walk_json(v)

def schemas(dom):
    for script in dom.nodes("script"):
        if script.a.get("type", "").lower() != "application/ld+json": continue
        try: data = json.loads("".join(c for c in script.children if isinstance(c, str)))
        except (ValueError, TypeError): continue
        for x in walk_json(data):
            t = x.get("@type", [])
            if t == "JobPosting" or isinstance(t, list) and "JobPosting" in t: yield x

def field(v):
    return clean(v) if isinstance(v, (str, int, float)) else ""

def schema_fields(x):
    org = x.get("hiringOrganization", {})
    locations = x.get("jobLocation") or []
    if isinstance(locations, dict): locations = [locations]
    loc = []
    for item in locations:
        if not isinstance(item, dict): continue
        a = item.get("address", {})
        if isinstance(a, str): loc.append(a)
        elif isinstance(a, dict): loc.append(", ".join(field(a.get(k)) for k in ("addressLocality", "addressRegion") if field(a.get(k))))
    sal = x.get("baseSalary") or {}
    if isinstance(sal, dict):
        value = sal.get("value", {})
        if isinstance(value, dict):
            amount = field(value.get("value")) or "–".join(field(value.get(k)) for k in ("minValue","maxValue") if field(value.get(k)))
            sal = " ".join(filter(None, [field(sal.get("currency")), amount, field(value.get("unitText"))])) if amount else ""
        else: sal = field(value)
    return dict(title=field(x.get("title")), employer=field(org.get("name")) if isinstance(org, dict) else field(org),
                location="; ".join(filter(None, loc)), posted=field(x.get("datePosted")), expires=field(x.get("validThrough")),
                salary=field(sal), job_type=", ".join(map(field,x["employmentType"])) if isinstance(x.get("employmentType"),list) else field(x.get("employmentType")))

def record(source, url, **values):
    title = clean(values.get("title"))
    if not title: return None
    f = {k: clean(values.get(k)) for k in ("title","employer","location","posted","expires","salary","job_type")}
    f["locality"] = region(f["location"])
    source_id = source["id"]
    f["sources"] = [{"id":source_id,"name":source["name"],"url":url}]
    f["id"] = sha256((source_id+"|"+url_key(url)+"|"+norm(title)+"|"+employer_key(f["employer"])).encode()).hexdigest()[:20]
    return f

def first(nodes):
    return next((n.string() for n in nodes if n.string()), "")

def detail(source, url, dom):
    structured = list(schemas(dom))
    if structured:
        return [r for x in structured if (r := record(source,url,**schema_fields(x)))]
    heading = first(dom.nodes("h1"))
    if not heading: return []
    body = dom.string()
    sid = source["id"]
    fields = dict(title=heading)
    if sid == "vtcrc":
        parts = re.split(r"\s+[–—]\s+", heading, maxsplit=1)
        if len(parts)==2: fields["title"],fields["employer"]=parts
        # VTCRC puts work location immediately after the job heading, before
        # the job description. Do not infer location from the campus footer.
        in_heading = False
        candidates = set()
        for node in dom.nodes():
            if node.tag == "h1" and node.string() == heading:
                in_heading = True
                continue
            if not in_heading or node.tag not in ("p", "h2", "h3", "h4"):
                continue
            line = node.string()
            if line.startswith("This is a") or line.casefold() == "job description":
                break
            match = re.fullmatch(r"(?:(?:On-site|Onsite|Location|Hybrid)\s*[:;]\s*)?([A-Za-z .'-]+,\s*(?:VA|Virginia))", line, re.I)
            if match:
                candidates.add(match.group(1))
        if len({location_key(x) for x in candidates}) == 1:
            fields["location"] = sorted(candidates)[0]
    if sid == "rbtc":
        def by_class(pattern):
            return first(n for n in dom.nodes() if re.search(pattern,n.a.get("class",""),re.I))
        fields["employer"]=by_class(r"listing-item__info--company|job-company|details-header__company")
        fields["location"]=by_class(r"listing-item__info--location|job-location|details-header__location")
        if not fields["location"]:
            fields["location"]=first(a for a in dom.nodes("a") if "maps.google" in a.a.get("href",""))
        fields["salary"]=by_class(r"listing-item__info--salary|job-salary")
        fields["posted"]=by_class(r"listing-item__date|job-date")
    if sid == "roanoke-chamber":
        fields["employer"]=first(a for a in dom.nodes("a") if "/directory/Details/" in a.a.get("href",""))
    if sid == "roanoke-times":
        h = next((n.a.get("content","") for n in dom.nodes("meta") if n.a.get("property")=="og:title"),"")
        # Do not extrapolate employer or place from unrelated page text.
        if " | " in h: h=h.split(" | ",1)[0]
        m=re.search(r"\s+in\s+([^,]+,\s*VA)\s*$",h,re.I)
        if m: fields["location"]=m.group(1)
    return [record(source,url,**fields)] if fields["title"] else []

def downtown(source, url, dom):
    out = []
    # Employer/Position pairs, not arbitrary headings or job description text.
    for n in dom.nodes():
        if n.tag not in ("p","div","li"): continue
        s = n.string()
        if not s.startswith("Employer:") or any(c.string().startswith("Employer:") for c in n.children if isinstance(c,Node) and c.tag in ("p","div","li")): continue
        employer = re.match(r"Employer:\s*(.*?)(?:\s+Position:|$)",s)
        if not employer: continue
        pos = re.search(r"Position:\s*(.+)$",s)
        if not pos and n.parent:
            siblings=n.parent.children
            for sib in siblings[siblings.index(n)+1:]:
                if not isinstance(sib,Node): continue
                pos=re.match(r"Position:\s*(.+)$",sib.string())
                if pos or sib.string(): break
        if pos:
            out.append(record(source,url,title=pos.group(1),employer=employer.group(1),location="Roanoke, VA"))
    return [x for x in out if x]


def regional_city(location):
    """Extract an explicit postal city/state from a location field; keep unknowns private."""
    # Only candidates from the existing Region 2 alias list, not the whole description.
    found = set()
    for aliases in PLACES.values():
        for name in aliases:
            if re.search(r"(?<![\w-])"+re.escape(name)+r"\s*,?\s*(?:VA|Virginia)\b", location, re.I):
                found.add(name)
    if len(found) == 1 and not re.search(r"\b(?:NC|WV|MD|TN|PA|KY|DC|CA|FL|TX|NY)\b", location):
        return next(iter(found))+", VA"
    return ""

def public_link(base, href):
    url=urljoin(base,href or "")
    parts=urlsplit(url)
    return url if parts.scheme=="https" and parts.hostname and not parts.username and not parts.password else ""

def job_table(source, url, dom):
    """Read public link-backed job table metadata; never fetch third-party URLs."""
    rows=[]
    for table in dom.nodes("table"):
        for tr in table.nodes("tr"):
            cells=[n for n in tr.children if isinstance(n,Node) and n.tag=="td"]
            if len(cells)!=4: continue
            title,employer,place,posted=(n.string() for n in cells)
            if not title or not employer or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",posted): continue
            anchor=next((a for a in cells[0].nodes("a") if a.a.get("href")),None)
            if not anchor: continue
            link=public_link(url,anchor.a.get("href"))
            if not link or urlsplit(link).hostname!="jobseq.eqsuite.com": continue
            rows.append(record(source,link,title=title,employer=employer,location=regional_city(place),posted=posted))
    return rows

def lyh_cards(source,url,dom):
    """Parse the regional board's published headings and links, never Indeed pages."""
    rows=[]; title=""; employer=""; location=""
    for n in dom.nodes():
        if n.tag=="h2":
            title=n.string(); employer=location=""
        elif n.tag=="h3" and title:
            parts=n.string().rsplit(" - ",1)
            if len(parts)==2:
                employer,place=parts
                location=regional_city(place)
        elif n.tag=="a" and title and employer and n.string().strip().casefold()=="learn more":
            link=public_link(url,n.a.get("href"))
            host=urlsplit(link).hostname or ""
            if host=="indeed.com" or host.endswith(".indeed.com"):
                rows.append(record(source,link,title=title,employer=employer,location=location))
            title=employer=location=""
    return rows

def chamber_cards(source,url,dom):
    """Read GrowthZone job cards; exact location only if stated in the card."""
    rows=[]
    for h in dom.nodes():
        if h.tag not in ("h2","h3","h4","h5"): continue
        a=next((a for a in h.nodes("a") if re.search(r"/jobs/(?:info|details)/",a.a.get("href",""),re.I)),None)
        if not a: continue
        link=public_link(url,a.a.get("href"))
        if not link or urlsplit(link).netloc!=urlsplit(url).netloc: continue
        title=a.string()
        if not title: continue
        # Walk only to the nearest card containing one distinct posting link and date.
        node=h.parent; card=None
        while node and node.tag not in ("body","html"):
            links={public_link(url,a.a.get("href")) for a in node.nodes("a") if re.search(r"/jobs/(?:info|details)/",a.a.get("href",""),re.I)}
            if len(links)>1: break
            if re.search(r"Posted\s+\d{1,2}/\d{1,2}/\d{4}",node.string()):
                card=node
                # Grow slightly to find employer member link if present.
                if any("/list/member/" in a.a.get("href","").lower() for a in node.nodes("a")): break
            node=node.parent
        if not card: continue
        employer=first(a for a in card.nodes("a") if "/list/member/" in a.a.get("href","").lower())
        if not employer:
            employer=next((i.a.get("alt","") for i in card.nodes("img") if i.a.get("alt","")), "")
        # No employer guessed from the regional board name.
        if not employer: continue
        m=re.search(r"Posted\s+(\d{1,2}/\d{1,2}/\d{4})",card.string())
        try: posted=datetime.strptime(m.group(1),"%m/%d/%Y").date().isoformat() if m else ""
        except ValueError: posted=""
        rows.append(record(source,link,title=title,employer=employer,location=regional_city(card.string()),posted=posted))
    return rows

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None

class Fetch:
    def __init__(self, delay):
        self.delay=delay
        self.last={}
        self.robots={}
        import certifi
        # Portable default; an explicit trust bundle may be supplied by the runner.
        cafile = os.environ.get("SSL_CERT_FILE") or certifi.where()
        self.opener=build_opener(NoRedirect(), HTTPSHandler(context=ssl.create_default_context(cafile=cafile)))
    def raw(self,url):
        origin=urlsplit(url).netloc
        wait=self.delay-(time.monotonic()-self.last.get(origin,0))
        if wait>0: time.sleep(wait)
        self.last[origin]=time.monotonic()
        with self.opener.open(Request(url,headers={"User-Agent":UA,"Accept":"text/html,application/json,text/plain"}),timeout=20) as res:
            data=res.read(8_000_001)
            if len(data)>8_000_000: raise ValueError("response too large")
            return data.decode(res.headers.get_content_charset() or "utf-8",errors="replace")
    def get(self,url):
        p=urlsplit(url)
        origin=f"{p.scheme}://{p.netloc}"
        if origin not in self.robots:
            rp=RobotFileParser()
            try: rp.parse(self.raw(origin+"/robots.txt").splitlines())
            except HTTPError as e:
                if e.code!=404: raise
                rp.parse([])
            self.robots[origin]=rp
        rp=self.robots[origin]
        if not rp.can_fetch(UA,url): raise PermissionError("robots.txt disallows fetch")
        return DOM(self.raw(url)).root

def collect_source(source,fetch,max_pages,max_jobs):
    url=source["url"]; mode=source["mode"]
    if mode in ("directory","feed","restricted"):
        status = {"directory":"directory","feed":"feed_required","restricted":"permission_required"}[mode]
        return [], status, source["note"]
    if mode=="downtown":
        jobs=downtown(source,url,fetch.get(url))
        return jobs,"partial" if jobs else "needs_review","Inline pairs; age/availability not checked; verify completeness."
    if mode in ("job_table","lyh_categories","chamber_cards"):
        parser={"job_table":job_table,"lyh_categories":lyh_cards,"chamber_cards":chamber_cards}[mode]
        pages=source.get("pages",[url])[:max_pages]
        jobs=[]; errors=[]
        for page in pages:
            try: jobs.extend(parser(source,page,fetch.get(page)))
            except Exception as e: errors.append(str(e))
            if len(jobs)>=max_jobs: break
        jobs=jobs[:max_jobs]
        msg=f"Public listing metadata only; {len(pages)} candidate index pages; {len(errors)} errors; partial coverage."
        if errors: msg+=" First error: "+errors[0]
        return jobs,"partial" if jobs else "needs_review",msg
    queue=[url]; seen=set(); links=set(); page_errors=[]
    host=urlsplit(url).netloc
    pattern=re.compile(source["pattern"],re.I)
    while queue and len(seen)<max_pages:
        p=queue.pop(0)
        if p in seen: continue
        seen.add(p)
        try: dom=fetch.get(p)
        except Exception as e: page_errors.append(str(e)); continue
        for a in dom.nodes("a"):
            href=urljoin(p,a.a.get("href",""))
            parsed=urlsplit(href)
            if parsed.scheme!="https" or parsed.netloc!=host: continue
            if pattern.search(parsed.path): links.add(href)
            elif ("next" in a.a.get("rel","").lower() or re.fullmatch(r"\d+|next\s*»?",a.string(),re.I)) and href not in seen:
                queue.append(href)
    jobs=[]; errors=list(page_errors)
    for link in sorted(links)[:max_jobs]:
        try:
            rows=detail(source,link,fetch.get(link))
            if not rows: errors.append("no detail extracted: "+link)
            jobs.extend(rows)
        except Exception as e: errors.append(f"{link}: {e}")
    # No complete claim from HTML link crawling: load-more controls and unlinked results may exist.
    status="partial" if jobs else "needs_review"
    message=f"{len(seen)} index pages; {len(links)} distinct detail links; {len(errors)} errors; pagination or unlinked results may be missing."
    if errors: message+=" First error: "+errors[0]
    return jobs,status,message

def dedup(rows):
    seen={}; seen_ids=set(); result=[]
    for job in rows:
        if job["id"] in seen_ids:
            continue
        seen_ids.add(job["id"])
        # Only merge different sources by exact normalized title, employer and locality;
        # never merge unknown/ambiguous work locations across boards.
        source=job["sources"][0]["id"]
        key=(norm(job["title"]),employer_key(job["employer"]),location_key(job["location"]))
        if not key[1] or not key[2] or job["locality"].startswith("Review"):
            key=(job["id"],)
        existing=seen.get(key)
        if existing and (job["id"]==existing["id"] or source not in {s["id"] for s in existing["sources"]}):
            for s in job["sources"]:
                if s not in existing["sources"]: existing["sources"].append(s)
            for f in ("posted","expires","salary","job_type"):
                if not existing[f] and job[f]: existing[f]=job[f]
            continue
        result.append(job); seen.setdefault(key,job)
    return result

def md(s):
    return clean(s).replace("|","\\|").replace("<","&lt;").replace(">","&gt;")

def write_report(path,data):
    path.mkdir(parents=True,exist_ok=True)
    (path/"jobs.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    rows=data["jobs"]
    fields=["id","title","employer","location","locality","posted","expires","salary","job_type","sources"]
    with (path/"jobs.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=fields)
        writer.writeheader()
        for r in rows: writer.writerow({**r,"sources":"; ".join(s["name"]+": "+s["url"] for s in r["sources"])})
    local=[r for r in rows if not r["locality"].startswith("Review")]
    lines=["# Region 2 employment landscape","",f"Collected: {data['collected_at']}","",
           f"**{len(local)} geographically matched postings; {len(rows)-len(local)} need location review.**",
           "", "These are observed advertisements, not verified vacancies or hires. Counts are partial until source coverage is validated.", "",
           "## Source coverage","","| Source | Status | Raw postings | Notes |","|---|---|---:|---|"]
    for s in data["coverage"]:
        lines.append(f"| [{s['name']}]({s['url']}) | {s['status']} | {s['count'] if s['count'] is not None else '—'} | {md(s['message'])} |")
    for heading,items in (("Region 2 matches",local),("Location review",[r for r in rows if r not in local])):
        lines+=["",f"## {heading}","","| Job title | Employer | Location | Listed date | Salary | Source |","|---|---|---|---|---|---|"]
        for r in sorted(items,key=lambda r:(r["locality"],r["employer"],r["title"])):
            links="; ".join(f"[{s['name']}]({s['url']})" for s in r["sources"])
            lines.append("| "+" | ".join([md(r[k]) or "—" for k in ("title","employer","location","posted","salary")]+[links])+" |")
    (path/"report.md").write_text("\n".join(lines)+"\n")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True,help="Private report output directory")
    p.add_argument("--source",action="append",help="Run only these source IDs")
    p.add_argument("--imports",type=Path,help="Directory of approved per-source CSV exports")
    p.add_argument("--max-pages",type=int,default=15)
    p.add_argument("--max-jobs",type=int,default=250)
    p.add_argument("--delay",type=float,default=2)
    args=p.parse_args()
    if args.delay<1 or args.max_pages<1 or args.max_jobs<1: p.error("Use positive bounds and delay >=1")
    sources=json.loads((ROOT/"sources.json").read_text())
    if args.source and set(args.source)-{s["id"] for s in sources}: p.error("Unknown source ID")
    fetch=Fetch(args.delay); all_rows=[]; coverage=[]
    for s in sources:
        file=args.imports/(s["id"]+".csv") if args.imports else None
        if args.source and s["id"] not in args.source:
            rows,status,message=[],"not_run","Excluded by command."
        else:
            try:
                if file and file.is_file():
                    with file.open(newline="",encoding="utf-8-sig") as f:
                        rows=[]
                        for row in csv.DictReader(f):
                            url=row.pop("url","")
                            if urlsplit(url).scheme not in ("https","http") or not urlsplit(url).hostname: raise ValueError("Missing or invalid posting URL")
                            r=record(s,url,**row)
                            if r: rows.append(r)
                    status,message="imported","Approved export; coverage and active status depend on provider."
                else: rows,status,message=collect_source(s,fetch,args.max_pages,args.max_jobs)
            except Exception as e: rows,status,message=[],"error",str(e)
        all_rows.extend(rows)
        coverage.append(dict(id=s["id"],name=s["name"],url=s["url"],status=status,count=len(rows) if status in ("partial","imported") else None,message=message))
        print(f"{s['id']}: {status} ({len(rows)} extracted)",flush=True)
    data=dict(collected_at=datetime.now(timezone.utc).isoformat(),coverage=coverage,jobs=dedup(all_rows))
    write_report(args.out,data)
    if not any(s["status"] in ("partial","imported") for s in coverage): raise SystemExit(2)

if __name__=="__main__": main()
