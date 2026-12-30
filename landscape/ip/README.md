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
backfill and geography matching, add trademark and research feeds, and validate the recurring pipeline against live feeds. Manual sample
records and aggregate source counts must remain visibly distinguished.
Membership eligibility: Ecosystem, Gold, Platinum and Titanium Partners. The demo uses the existing MVP visibility; this eligibility label does not implement authenticated Novi membership enforcement. Cadence: quarterly digest with weekly updates; install the default-branch workflow to activate the schedule.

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
has fixture tests but still requires live official-file validation. Missing credentials are reported separately from collection failure.

## NSF award collection reliability

The collector requests award start dates with `startDateStart` and
`startDateEnd` and uses a zero-based offset. It requests complete response
windows of up to 250 records. When the service reports more matches than it
returns, the collector divides the date range into non-overlapping subranges
until each can be retrieved in one response. This avoids unstable ordering
of equal-date awards at offset-page boundaries. Returned counts, unique IDs,
award dates and state are validated; a truncated or contradictory response
retains the last good snapshot rather than silently publishing incomplete
data. A single-day result that cannot fit fails closed.

## MVP upgrade: official-source preflight

The dashboard is quarter-to-date from captured dated records. The report inventory
remains rolling 365 days; historical patent trend uses up to five years of imported
records. All totals remain explicitly partial until actual source release coverage
has been validated. NIH uses award notice dates; NSF uses award start dates, which
are distinct events. NIH and NSF statewide fetches are filtered to Region 2 by
county FIPS where supplied, otherwise conservative city proxy. No award amounts
are combined across programs. Organizations are matched by normalized exact name,
not verified legal entity identifiers.

1. Obtain a USPTO Open Data Portal API key and set it as the environment variable
   `USPTO_API_KEY` (never commit it). Public NIH and NSF APIs require no key.
2. Run `python3 landscape/ip_refresh.py --days 42` from the repository root.
   The first 42-day overlap is a preflight, not a complete quarter or year.
   Verify the source status, date range, catalog listings, row counts and sample
   geography. On failure, the command exits nonzero and retains the previous good
   source snapshots. Raw files go in ~/.cache/rbia-ip, outside the repository.
3. Download official PatentsView grant and pregrant data (both from consistent
   releases per family). Get the patent/application, disambiguated location,
   assignee and inventor tables. Place the original .tsv or .tsv.zip files
   named g_patent, g_location_disambiguated, g_assignee_disambiguated,
   g_inventor_disambiguated, pg_published_application, pg_location_disambiguated,
   pg_assignee_disambiguated and pg_inventor_disambiguated in one folder.
   Run:

       python3 landscape/ip_patentsview.py ~/patentsview --start 2021-10-01 --end 2026-12-24 --output /tmp/rbia-ip-history.json
       python3 landscape/ip_refresh.py --history /tmp/rbia-ip-history.json --days 42

   Historical count uses county FIPS of inventor or assignee; applicant-only
   applications may be missed. Compare release coverage against known totals,
   including complete publication weeks at the junction with weekly XML. Do not
   claim that the two geography methods are identical or that every quarter is complete.
4. Run `python3 landscape/build.py && python3 landscape/check_assets.py`,
   review the generated issue and Admin, then commit successful compact snapshots
   and generated reports. No raw national archives or credentials belong in Git.
5. Install .github/workflows/landscape-ip.yml and the guarded Labs deployment
   receiver on main. The workflow runs Monday at 15:30 UTC and can be dispatched
   manually. NIH and NSF collection starts without USPTO credentials. To enable
   weekly patent collection, add repository Actions secret USPTO_API_KEY; no
   credential is required for the public research feeds. Missing credentials,
   retained data, and source failure are distinguished in Admin. The scheduler
   builds and publishes validated output, verifies deployment and flags failed
   collection afterward. Historical PatentsView imports remain manual.
   Verify the first run and the next scheduled run; assess runner storage,
   run time and ODP archive access limits before enabling patent downloads.


Pending: validated live collection, completeness auditing, publication-to-grant
family matching, assignment/trademark feeds, institution licensing catalog feeds,
controlled organization alias mapping, and Novi access enforcement. The demo
should remain marked partial until these coverage boundaries are understood.
