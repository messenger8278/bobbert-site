"""Monthly rollups of approved reports; no external collection or inferred outcomes."""
from calendar import monthrange
from collections import Counter
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse
import json
from executive_intelligence import newest_signals, differences

KINDS = {
    "startup": "Startup briefings",
    "formations": "Business formation briefings",
    "nofo": "NOFO briefings",
    "employment": "Employment briefings",
    "qcew": "Covered employment",
    "legislative": "Legislative intelligence",
    "events": "Event tracking",
}


def summarize(month, as_of, issues, classify):
    start = date.fromisoformat(month + "-01")
    end = start.replace(day=monthrange(start.year, start.month)[1])
    if as_of < start:
        raise ValueError("Publication date precedes reporting month")
    through = min(end, as_of)
    groups = {k: [] for k in KINDS}
    for day, slug, issue in sorted(issues, key=lambda x: (x[0], x[1]), reverse=True):
        kind = classify(issue)
        if kind not in groups or day > as_of:
            continue
        if kind == "formations":
            f = issue["formations"]
            if date.fromisoformat(f["start"]) > through or date.fromisoformat(f["end"]) < start:
                continue
        elif kind not in {"qcew", "legislative", "events"} and not start <= day <= through:
            continue
        if kind == "employment":
            collected = datetime.fromisoformat(issue["employment"]["collected_at"]).astimezone(ZoneInfo("America/New_York")).date()
            if not start <= collected <= through:
                continue
        groups[kind].append((day, slug, issue))

    if not any(groups.values()):
        raise ValueError("No source reports for this month")
    for kind in ("qcew", "legislative", "events"):
        groups[kind] = groups[kind][:1]
    refs = [{"date": day.isoformat(), "slug": slug, "title": issue["title"].split(" | ", 1)[0], "kind": kind}
            for kind, group in groups.items() for day, slug, issue in group]
    # Each calendar day is taken from the latest published report covering it.
    # This handles overlapping weeks and months without summing repeated snapshots.
    covered = {}
    for _, slug, issue in groups["formations"]:
        f = issue["formations"]
        day = max(start, date.fromisoformat(f["start"]))
        last = min(through, date.fromisoformat(f["end"]))
        while day <= last:
            covered.setdefault(day.isoformat(), (slug, f))
            day += timedelta(days=1)
    localities = Counter()
    weekly = Counter()
    for day, (slug, f) in covered.items():
        weekly[slug] += 0
        for record in f["records"]:
            if record["date"] == day:
                localities[f["localities"][record["locality"]]] += 1
                weekly[slug] += 1
    formation = None
    if covered:
        formation = {"count": sum(localities.values()), "days": len(covered),
                     "expected_days": (through-start).days+1,
                     "top_localities": localities.most_common(5),
                     "periods": [{"slug": slug, "start": min(d for d, v in covered.items() if v[0] == slug),
                                  "end": max(d for d, v in covered.items() if v[0] == slug), "count": count}
                                 for slug, count in sorted(weekly.items())]}

    employment = None
    if groups["employment"]:
        _, slug, issue = max(groups["employment"], key=lambda x: datetime.fromisoformat(x[2]["employment"]["collected_at"]))
        e = issue["employment"]
        jobs = [j for j in e["postings"] if not j["locality"].startswith("Review")]
        collected = [s for s in e["coverage"] if s["status"] in ("partial", "imported")]
        employment = {"slug": slug, "date": datetime.fromisoformat(e["collected_at"]).astimezone(ZoneInfo("America/New_York")).date().isoformat(),
                      "count": len(jobs), "collected": len(collected), "registered": len(e["coverage"]),
                      "employers": len({j["employer"] for j in jobs if j["employer"]}),
                      "top_localities": Counter(j["locality"] for j in jobs).most_common(5),
                      "top_employers": Counter(j["employer"] for j in jobs if j["employer"]).most_common(5)}
    # Keep the newest mention of each stable item ID across the month.
    startups = {}
    for _, slug, issue in groups["startup"]:
        for item in issue["items"]:
            startups.setdefault(item["id"], {"id": item["id"], "title": item["title"], "slug": slug, "timing": item.get("date", ""),
                                            "summary": item["summary"]})
    funding = None
    if groups["nofo"]:
        day, slug, issue = groups["nofo"][0]
        funding = {"slug": slug, "date": day.isoformat(), "current": [], "watch": []}
        for item in {i["id"]: i for i in issue["items"]}.values():
            watch = item["category"].casefold() == "funding watchlist"
            funding["watch" if watch else "current"].append(
                {"id": item["id"], "title": item["title"], "timing": item.get("timing" if watch else "date", "TBD"), "summary": item["summary"]})

    qcew, policy, events = newest_signals(groups, as_of)
    data = {"schema_version": 2, "month": month, "through": through.isoformat(), "as_of": as_of.isoformat(),
            "partial_month": through < end, "sources": refs,
            "formations": formation, "employment": employment,
            "startup": list(startups.values()), "funding": funding, "qcew": qcew, "policy": policy, "events": events,
            "highlights": [], "funding_focus": [], "event_focus": [], "actions": []}
    previous = next(((slug, issue["executive"]) for day, slug, issue in sorted(issues, reverse=True)
                     if day < as_of and classify(issue) == "executive"), None)
    data["changes"] = differences(data, previous)
    stats = []
    if qcew and qcew["monthly"]:
        latest = qcew["monthly"][-1]
        stats.append(f'{latest["jobs"]:,} covered jobs ({latest["month"]}; {(latest["jobs"]/latest["prior_jobs"]-1):+.2%} YoY)')
    if formation:
        stats.append(f'{formation["count"]:,} registrations over {formation["days"]} covered days')
    if employment:
        stats.append(f'{employment["count"]:,} observed job postings in the latest snapshot')
    if groups["startup"]:
        stats.append(f'{len(startups)} distinct startup developments')
    if funding:
        stats.append(f'{len(funding["current"])} current funding opportunities')
    label = start.strftime("%B %Y") + (" month-to-date" if through < end else "")
    return {"report_type": "executive", "title": "Executive Briefing",
            "summary": f'{label}: ' + "; ".join(stats) + ".",
            "lead": f'A synthesis of {len(refs)} approved Landscape Reports for {label}. Figures reflect the coverage and publication dates of the underlying reports, not a complete economic census.',
            "items": [], "executive": data}


def esc(value):
    return escape(str(value), quote=True)


def link(slug, label):
    return f'<a href="/landscape-reports/{esc(slug)}/">{esc(label)}</a>'


def count_list(rows):
    return "<ul>" + "".join(f"<li>{esc(name)}: <strong>{count:,}</strong></li>" for name, count in rows) + "</ul>"


def render_executive(data):
    if data.get("schema_version") == 2:
        from executive_dashboard import render_dashboard
        return render_dashboard(data)
    month = date.fromisoformat(data["month"] + "-01").strftime("%B %Y")
    f, e, s, n = (data[k] for k in ("formations", "employment", "startup", "funding"))
    metrics = [(f'{f["count"]:,}' if f else "—", "Business registrations"),
               (f'{e["count"]:,}' if e else "—", "Observed job postings"),
               (len(s) if any(r["kind"] == "startup" for r in data["sources"]) else "—", "Distinct startup developments"),
               (len(n["current"]) if n else "—", "Current funding opportunities")]
    out = ['<link rel="stylesheet" href="/landscape-reports/employment.css?v=1">',
           f'<p><strong>Reporting period:</strong> {esc(month)} through {esc(data["through"])}'
           + (' · Month-to-date edition' if data["partial_month"] else '') + '.</p>',
           '<section class="block"><h2>At a glance</h2><div class="employment-metrics">'
           + "".join(f'<div><strong>{esc(v)}</strong><span>{esc(label)}</span></div>' for v, label in metrics)
           + '</div><p class="sources">Business registrations cover reported days; employment and funding reflect latest published snapshots. A dash indicates no source report.</p></section>']
    if data["highlights"]:
        out.append('<section class="block"><h2>Executive takeaways</h2><ul>' + "".join(
            f'<li>{esc(h["text"])} ({link(h["slug"], "Source briefing")})</li>' for h in data["highlights"]) + '</ul></section>')
    out.append('<section class="block"><h2>Business formation</h2>')
    if f:
        out.append(f'<p><strong>{f["count"]:,} registrations</strong> across {f["days"]} of {f["expected_days"]} elapsed days. '
                   'Coverage gaps are unknown, not zero. Registrations are not confirmed business openings.</p>'
                   '<div class="employment-summary"><div><h3>Reported periods</h3><ul>'
                   + "".join(f'<li>{link(p["slug"], p["start"] + " – " + p["end"])}: <strong>{p["count"]:,}</strong></li>' for p in f["periods"])
                   + '</ul></div><div><h3>Leading localities</h3>' + count_list(f["top_localities"]) + '</div></div>')
    else:
        out.append('<p>No published formation coverage for this period.</p>')
    out.append('</section><section class="block"><h2>Regional employment</h2>')
    if e:
        out.append(f'<p>Latest snapshot ({link(e["slug"], e["date"])}): <strong>{e["count"]:,}</strong> observed postings from '
                   f'{e["collected"]} of {e["registered"]} registered sources, representing {e["employers"]} distinct reported employer names. '
                   'Not an estimate of vacancies or hiring; snapshots are never summed.</p>'
                   '<div class="employment-summary"><div><h3>Leading areas</h3>' + count_list(e["top_localities"])
                   + '</div><div><h3>Leading reported employers</h3>' + count_list(e["top_employers"]) + '</div></div>')
    else:
        out.append('<p>No published employment snapshot this month.</p>')
    out.append('</section><section class="block"><h2>Startup and commercialization activity</h2>')
    if s:
        out.append(f'<p>{len(s)} distinct developments across {sum(r["kind"] == "startup" for r in data["sources"])} startup briefings; repeated mentions are counted once. Timing reflects the source report, not verified current status.</p><ul>'
                   + "".join(f'<li>{link(i["slug"], i["title"])}' + (f' — {esc(i["timing"])}' if i["timing"] else '') + '</li>' for i in s) + '</ul>')
    else:
        out.append('<p>No published startup developments this month.</p>')
    out.append('</section><section class="block"><h2>Funding pipeline</h2>')
    if n:
        out.append(f'<p>As reported in the {link(n["slug"], n["date"])} NOFO briefing. {len(n["current"])} current opportunities and {len(n["watch"])} on the watchlist; not awards or committed regional funding.</p>'
                   '<div class="employment-summary"><div><h3>Current opportunities</h3><ul>'
                   + "".join(f'<li>{esc(i["title"])} — {esc(i["timing"])}</li>' for i in n["current"])
                   + '</ul></div><div><h3>Watchlist</h3><ul>'
                   + "".join(f'<li>{esc(i["title"])} — {esc(i["timing"])}</li>' for i in n["watch"]) + '</ul></div></div>')
    else:
        out.append('<p>No published NOFO briefing this month.</p>')
    out.append('</section><section class="block"><h2>Source reports</h2><ul>'
               + "".join(f'<li>{link(r["slug"], r["title"])} · {esc(r["date"])}</li>' for r in sorted(data["sources"], key=lambda r: (r["date"], r["slug"]), reverse=True))
               + '</ul><p class="sources">This edition is frozen at preparation time. It uses published reports only; no new external claims are introduced. Source links may contain later corrections.</p></section>')
    return "".join(out)


def main():
    from build import read_issues, report_type
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("month", help="YYYY-MM")
    parser.add_argument("as_of", type=date.fromisoformat, help="Publication date YYYY-MM-DD")
    args = parser.parse_args()
    issue = summarize(args.month, args.as_of, read_issues(), report_type)
    target = Path(__file__).with_name("issues") / f"{args.as_of}-executive.json"
    # Never overwrite reviewed narrative or frozen metrics without explicit review.
    with target.open("x", encoding="utf-8") as out:
        json.dump(issue, out, indent=2, ensure_ascii=False)
        out.write("\n")
    print(target)


if __name__ == "__main__":
    main()
