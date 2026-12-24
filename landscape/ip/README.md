# Translation and Commercialization Activity Digest — demo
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
Membership eligibility: Gold, Platinum and Titanium Partners. The demo uses the existing MVP visibility; this eligibility label does not implement authenticated Novi membership enforcement. Intended cadence: quarterly digest with weekly updates; no active scheduler.

## National weekly XML import (offline adapter)
Download the official weekly grant bibliographic ZIPs and patent application XML
ZIPs from https://data.uspto.gov/bulkdata/datasets/ptblxml and the Open Data Portal
application data products, respectively. For a first baseline obtain the preceding
52 weeks. Use original source files, not arbitrary third-party exports.
Keep raw source files outside the Git repository. For example:

    python3 landscape/ip_bulk_import.py ~/patent-data/*.zip --output /tmp/patents-ip.json
    python3 landscape/ip_prepare.py YYYY-MM-DD --patent-bulk /tmp/patents-ip.json

The importer reads all supplied documents, regardless of assignee, and retains
matches for a conservative list of regional city/state proxies for inventors and
assignees/applicants. This is not a comprehensive county geocoder; records with
unlisted places, missing geographies or unsupported names can be missed. Counts
are for the supplied files only, not verified weekly completeness. The XML adapter
has fixture tests but still requires live official-file validation. Do not
schedule until completeness and refresh checks are implemented.
