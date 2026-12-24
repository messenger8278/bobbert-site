# Intellectual Property & Innovation Briefing — demo
The 2026-12-24 edition is a point-in-time demo. It combines a manually reviewed
public-document sample (reviewed.json) and existing dated SBA/USAspending award
snapshots. It does not call external APIs or claim comprehensive coverage.
Regenerate with `python3 landscape/ip_prepare.py 2026-12-24`, then
`python3 landscape/build.py` and `python3 landscape/check_assets.py`.
Do not rerun an archived edition against a newer snapshot; the checked-in issue
is authoritative for that publication. For the next edition, update the reviewed
sources and use the new date. A future production collector should fetch and
validate USPTO ODP publication, grant and assignment data, implement historic
backfill and geography matching, add trademark and research feeds, and connect
the weekly scheduler only after successful live validation. Manual sample
records and aggregate source counts must remain visibly distinguished.
Membership eligibility is unassigned; the demo follows existing MVP visibility.
