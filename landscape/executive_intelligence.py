"""Additional executive signals and week-to-week comparisons of frozen editions."""
from datetime import date, timedelta


def newest_signals(groups, as_of):
    """Capture latest as-of snapshots, rather than claiming monthly counts."""
    qcew = policy = events = None
    if groups["qcew"]:
        day, slug, issue = groups["qcew"][0]
        q = issue["qcew"]
        monthly = [r for r in q.get("monthly", []) if date.fromisoformat(r["month"] + "-01") <= as_of]
        qcew = {"slug": slug, "issue_date": day.isoformat(), "status": q["status"],
                "checked": q.get("monthly_checked", q["analysis_date"]),
                "monthly": [{"month": r["month"], "jobs": r["jobs"], "prior_jobs": r["prior_jobs"]}
                            for r in monthly[-6:]],
                "insights": q.get("insights", [])}
    if groups["legislative"]:
        day, slug, issue = groups["legislative"][0]
        # Store published analysis, not lobbyist emails, contact details or original URLs.
        policy = {"slug": slug, "issue_date": day.isoformat(), "headline": issue["headline"],
                  "summary": issue["summary"], "note": issue.get("source_note", ""),
                  "items": [{"title": i["title"], "summary": i["summary"],
                             "status": i["organization_status"], "implication": i["member_play"]}
                            for i in issue["items"]],
                  "dates": issue.get("dates", [])}
    if groups["events"]:
        day, slug, issue = groups["events"][0]
        horizon = as_of + timedelta(weeks=6)
        # Executive distribution is broader than the staff channel: use only published
        # Novi listings, not Slack notes or inferred staff responsibilities.
        public_events = [e for e in issue["events"] if e.get("source_kind") == "novi" and e.get("date")
                         and date.fromisoformat(e["date"]) <= horizon
                         and date.fromisoformat(e.get("end_date") or e["date"]) >= as_of]
        events = {"slug": slug, "issue_date": day.isoformat(), "start": as_of.isoformat(),
                  "through": horizon.isoformat(),
                  "coverage": issue.get("event_coverage", {}).get("novi", {}).get("status", "not_collected"),
                  "items": [{"id": e["id"], "title": e["title"], "date": e["date"],
                             "status": e["date_status"], "summary": e["summary"], "source": e["source"]}
                            for e in sorted(public_events, key=lambda e: (e["date"], e["title"]))]}
    return qcew, policy, events


def differences(data, previous):
    if not previous:
        return {"previous": None, "notes": [
            "Expanded baseline: first executive edition combining all available report families. No earlier dated Executive Briefing is available for a week-to-week comparison."
        ]}
    slug, old = previous
    notes = []
    same_month = old["month"] == data["month"]
    if not same_month:
        notes.append("Reporting month changed; month-to-date totals are not directly comparable.")
    for key, label in (("formations", "Business registrations"), ("employment", "Observed job postings")):
        before, after = old.get(key), data.get(key)
        if not before or not after:
            if bool(before) != bool(after):
                notes.append(f"{label}: {'coverage added' if after else 'no source in current reporting period'}.")
        elif key == "formations" and same_month and (before["count"], before["days"]) != (after["count"], after["days"]):
            notes.append(f'{label}: {before["count"]:,} over {before["days"]} covered days → {after["count"]:,} over {after["days"]} covered days (cumulative coverage, not a growth rate).')
        elif key == "employment" and (before["count"], before["date"], before["collected"], before["registered"]) != (after["count"], after["date"], after["collected"], after["registered"]):
            notes.append(f'{label}: {before["count"]:,} ({before["date"]}; {before["collected"]}/{before["registered"]} sources) → {after["count"]:,} ({after["date"]}; {after["collected"]}/{after["registered"]} sources). Coverage and listing turnover can change; not a hiring trend.')
    before, after = old.get("qcew"), data.get("qcew")
    if after and after["monthly"]:
        new = after["monthly"][-1]
        prior = before["monthly"][-1] if before and before.get("monthly") else None
        if not prior:
            notes.append(f'QCEW employment baseline added: {new["jobs"]:,} covered jobs ({new["month"]}).')
        elif prior != new:
            notes.append(f'QCEW: {prior["month"]} {prior["jobs"]:,} covered jobs → {new["month"]} {new["jobs"]:,}; observed periods, not weekly hires.')
        elif before.get("status") != after.get("status"):
            notes.append(f'QCEW: observation unchanged; source-check status is {after["status"]}.')
    elif before and before.get("monthly"):
        notes.append("QCEW: no monthly observation available in the current source snapshot.")
    if same_month:
        old_startup = {i.get("id", i["title"]): i for i in old.get("startup", [])}
        # Older editions predate stable IDs in this rollup; use titles for that one transition.
        if any("id" not in i for i in old.get("startup", [])):
            old_startup = {i["title"]: i for i in old.get("startup", [])}
            new_startup = {i["title"]: i for i in data["startup"]}
        else:
            new_startup = {i.get("id", i["title"]): i for i in data["startup"]}
        added = [i["title"] for k, i in new_startup.items() if k not in old_startup]
        changed = [i["title"] for k,i in new_startup.items() if k in old_startup and
                   any(i.get(field) != old_startup[k].get(field) for field in ("timing","summary"))]
        if added: notes.append("New startup developments: " + "; ".join(added[:5]) + ".")
        if changed: notes.append("Updated startup developments: " + "; ".join(changed[:5]) + ".")
    a, b = old.get("funding"), data.get("funding")
    if a and b:
        use_ids = all("id" in i for group in (a,b) for key in ("current","watch") for i in group[key])
        def items(group):
            return {(i["id"] if use_ids else i["title"]): (key, i) for key in ("current","watch") for i in group[key]}
        aa, bb = items(a), items(b)
        started = [i["title"] for k,(_,i) in bb.items() if k not in aa]
        moved = [i["title"] for k,(status,i) in bb.items() if k in aa and (status,i.get("timing")) != (aa[k][0],aa[k][1].get("timing"))]
        dropped = [i["title"] for k,(_,i) in aa.items() if k not in bb]
        if started: notes.append("Funding tracker additions: " + "; ".join(started[:5]) + ".")
        if moved: notes.append("Funding timing or tracker status changed: " + "; ".join(moved[:5]) + ".")
        revised = [i["title"] for k,(_,i) in bb.items() if k in aa and aa[k][1].get("summary") is not None and i.get("summary") != aa[k][1].get("summary") and i["title"] not in moved]
        if revised: notes.append("Funding details revised in the source tracker: " + "; ".join(revised[:5]) + ".")
        if dropped: notes.append("No longer listed in the latest funding tracker (status not independently verified): " + "; ".join(dropped[:5]) + ".")
    elif bool(a) != bool(b):
        notes.append("Funding tracker: " + ("coverage added." if b else "no source for this reporting month."))
    for k,label in (("policy","Legislative intelligence"),("events","Calendar outlook")):
        a,b=old.get(k),data.get(k)
        if b and not a:
            notes.append(f"{label}: added to executive coverage.")
        elif a and b and k == "events":
            prior_events = {i["id"]: i for i in a["items"]}
            next_events = {i["id"]: i for i in b["items"]}
            new_events = [i["title"] for k,i in next_events.items() if k not in prior_events]
            revised_events = [i["title"] for k,i in next_events.items() if k in prior_events and (i["date"],i["status"]) != (prior_events[k]["date"],prior_events[k]["status"])]
            removed_events = [i["title"] for k,i in prior_events.items() if k not in next_events and i["date"] >= b["start"]]
            if new_events: notes.append("Newly visible in the six-week calendar: " + "; ".join(new_events[:4]) + ".")
            if revised_events: notes.append("Calendar timing or status changed: " + "; ".join(revised_events[:4]) + ".")
            if removed_events: notes.append("No longer in the six-week calendar (not necessarily canceled): " + "; ".join(removed_events[:4]) + ".")
        elif a and b and a["issue_date"] != b["issue_date"]:
            notes.append(f'{label}: latest source edition {b["issue_date"]}, previously {a["issue_date"]}.')
        elif a and not b:
            notes.append(f"{label}: source unavailable.")
    return {"previous": slug, "notes": notes or ["No material differences identified in the tracked indicators and source editions. This is not evidence of zero regional activity."]}
