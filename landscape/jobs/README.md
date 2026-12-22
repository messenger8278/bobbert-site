# Region 2 Jobs Collector – Phase 1

This is a private intake tool for Landscape Reports. The approved Employment Landscape Briefing uses the collector’s whitelisted output; collection itself does not publish or modify the website.

## Run
Requires Python 3.10+ and ordinary access to public websites. Install the pinned dependency into a virtual environment. No API key. TLS verification uses the certifi trust bundle unless the runner explicitly specifies SSL_CERT_FILE.

```sh
python3 -m venv /path/to/private-venv
source /path/to/private-venv/bin/activate
python -m pip install -r landscape/jobs/requirements.txt
python landscape/jobs/collect.py --out "$HOME/Documents/Region2Jobs/$(date +%F)"
```

Start with one provider:
```sh
python3 landscape/jobs/collect.py --source rbtc --out "$HOME/Documents/Region2Jobs/test"
```

Review each source's terms of use and permission to collect and reuse listing metadata before use; use official feeds wherever available. The HTTP collector checks robots.txt, limits requests, refuses redirects rather than silently following them, and sends an identifying user agent. Do not bypass access controls, CAPTCHAs or restrictions. Request a feed if blocked.

## Output
- report.md – consolidated table of postings with source coverage, location matches and a separate location-review section.
- jobs.csv – structured data for analysis.
- jobs.json – full structured metadata suitable for a future report generator.

All output is private until approved. Do not publish automatically or commit raw snapshots to the public repository. The report only stores metadata and source links, not complete job descriptions. A posting is not a verified vacancy.

## Source plan
The registry tracks all twelve initial destinations. RBTC and VTCRC have working detail-link adapters; Downtown Roanoke uses inline listings. The first live run found a 403 at Roanoke Regional Chamber and a robots.txt restriction at Roanoke Times; automated collection from both is disabled pending authorized access. Their markup and pagination must be verified during the first network-enabled run, and coverage remains partial even when results are extracted. Location and employer fields may be missing if source markup has no matching metadata.

Get2KnowNoke and Greater Roanoke Works use dynamic pages and should be connected via approved provider exports/API feeds. The remaining five destinations are directories, not five independent sets of vacancies. Do not count their recycled links or scrape Indeed/LinkedIn without authorized access.

An approved CSV from any listed provider can be placed at `<imports>/<source-id>.csv` and read using:
```sh
python3 landscape/jobs/collect.py --imports /path/to/approved-exports --out /path/to/private-report
```
CSV headers: `title,employer,location,posted,expires,salary,job_type,url`. Title and a valid HTTP(S) posting URL are necessary. Dates and salary are retained as supplied, not estimated.

## Geography and duplicates
GO Virginia Region 2 covers 12 counties and five independent cities. The initial postal-name dictionary is intentionally conservative and not a geocoder: ambiguous places, remote-only postings and unrecognized towns stay in a review queue. Roanoke city/county are not distinguished without additional evidence. See Virginia DHCD's Regional Council Manual (April 2026), Region 2: https://www.dhcd.virginia.gov/sites/default/files/DocX/gova/regional-materials/gova-rc-manual-april2026.pdf

Exact title/employer/location matches across distinct providers are consolidated with links to every contributing board; postings with differing employer names or work locations may remain duplicates. Same-source distinct posting IDs are retained. Cross-source matches are candidates for verification, not proof of the same requisition. Counts are posting counts, not position/headcount totals. No closures or hiring rates inferred. Downtown Roanoke postings are assigned to the board’s Roanoke service area, not independently verified city/county worksites.

## Next steps
1. Validate sample records, completeness, pagination and source terms on a network-enabled runner. Confirm feeds for dynamic boards.
2. Expand geographic discovery to the Lynchburg/Central Virginia area, Alleghany Highlands and other Region 2 localities. Add employer sites if needed.
3. Run the daily snapshot wrapper on an approved persistent runner; compare reliable consecutive snapshots before inferring new or no-longer-observed postings.
4. Prepare weekly issues for editorial review, and expand to monthly trend analysis only after coverage is sufficient.

## Tests
```sh
python3 -m unittest discover -s landscape/jobs -v
```
Tests use synthetic fixtures. The original live run was performed on the user’s Mac; this revision addresses observed parsing and coverage issues but requires a fresh live verification.

## Daily history and reviewed publication

Daily collection creates a new timestamped private folder for each run, including
failed runs, under its Eastern-calendar collection date. It never overwrites a
previous run or publishes automatically. Run this on the chosen persistent runner
with the environment prepared above:

```sh
python landscape/jobs/daily.py --root "$HOME/Documents/Region2Jobs/history"
```

For scheduling, run that command with the absolute virtualenv Python and a
persistent private output directory. The wrapper returns the collector exit code.
A scheduler is not installed by this repository; select an always-on runner and
configure its logging and alerting before going unattended.

After editorial review of a snapshot and permission to reuse the listing metadata:

```sh
python3 landscape/jobs/prepare_issue.py /path/to/private/jobs.json 2026-12-22
python3 landscape/build.py
python3 landscape/check_assets.py
```

The importer exports only selected job metadata and source URLs, count/status
information, and collection timestamp; no raw diagnostics, descriptions or
private/internal notes. It refuses to overwrite an existing issue by default.
Review the generated issue and page before committing. The public repository and
JSON feed contain the approved metadata. Employment issues use the
YYYY-MM-DD-employment slug, so the existing date-only issue URL remains intact.

## Regional expansion

Opportunity Lynchburg, Say Yes to LYH Region and the Lynchburg Regional Business
Alliance are prototype adapters. The first reads linked entries from the public
job-results table; the second reads the first page of each regional category
and retains its advertised destination link; the third reads visible member
job cards. They do not fetch the third-party JobsEQ or Indeed destination pages.
Respect publisher and provider access/redistribution terms; prefer an authorized
feed. Unresolved or non-Region 2 work locations remain in the private snapshot
and are withheld from the published issue.
