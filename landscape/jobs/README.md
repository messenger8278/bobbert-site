# Region 2 Jobs Collector – Phase 1

This is a private intake tool for the Landscape Reports project. It does not modify the website, existing reports, deployment or theme.

## Run
Requires Python 3.10+ and ordinary access to public websites. No dependencies or API key.

```sh
python3 landscape/jobs/collect.py --out "$HOME/Documents/Region2Jobs/$(date +%F)"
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
The registry tracks all twelve initial destinations. RBTC, Roanoke Regional Chamber, VTCRC and Roanoke Times have identifiable detail links; Downtown Roanoke uses inline listings. These five have prototype HTML adapters. Their markup and pagination must be verified during the first network-enabled run, and coverage remains partial even when results are extracted. Location and employer fields may be missing if source markup has no matching metadata.

Get2KnowNoke and Greater Roanoke Works use dynamic pages and should be connected via approved provider exports/API feeds. The remaining five destinations are directories, not five independent sets of vacancies. Do not count their recycled links or scrape Indeed/LinkedIn without authorized access.

An approved CSV from any listed provider can be placed at `<imports>/<source-id>.csv` and read using:
```sh
python3 landscape/jobs/collect.py --imports /path/to/approved-exports --out /path/to/private-report
```
CSV headers: `title,employer,location,posted,expires,salary,job_type,url`. Title and a valid HTTP(S) posting URL are necessary. Dates and salary are retained as supplied, not estimated.

## Geography and duplicates
GO Virginia Region 2 covers 12 counties and five independent cities. The initial postal-name dictionary is intentionally conservative and not a geocoder: ambiguous places, remote-only postings and unrecognized towns stay in a review queue. Roanoke city/county are not distinguished without additional evidence. See Virginia DHCD's Regional Council Manual (April 2026), Region 2: https://www.dhcd.virginia.gov/sites/default/files/DocX/gova/regional-materials/gova-rc-manual-april2026.pdf

Exact title/employer/location matches across distinct providers are consolidated with links to every contributing board; postings with differing employer names or work locations may remain duplicates. Same-source distinct posting IDs are retained. Cross-source matches are candidates for verification, not proof of the same requisition. Counts are posting counts, not position/headcount totals. No closures or hiring rates inferred.

## Next steps
1. Validate sample records, completeness, pagination and source terms on a network-enabled runner. Confirm feeds for dynamic boards.
2. Expand geographic discovery to the Lynchburg/Central Virginia area, Alleghany Highlands and other Region 2 localities. Add employer sites if needed.
3. Persist daily snapshots in a private data store; track new, seen again, and no longer observed postings (not confirmed closures) only after reliable comparable runs.
4. Add a reviewed Talent / Employment Landscape report type to the existing generator and deploy separately after review.

## Tests
```sh
python3 -m unittest discover -s landscape/jobs -v
```
Tests use synthetic fixtures, not live listings. Live network access was unavailable during prototype development.
