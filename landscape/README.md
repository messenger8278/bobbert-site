# Landscape Reports

This belongs on the `labs-site` branch of `messenger8278/bobbert-site`. The generated files live under `public/landscape-reports`. The branch's existing Cloudflare deployment serves them at `/landscape-reports/`.

## Review and publish

Keep unpublished candidates in a private Sheet or another private workspace. The repository is public. Source registry entries can be maintained in a private Sheet and exported to `sources.csv` when approved for publication.

Create one `landscape/issues/YYYY-MM-DD.json` or `landscape/issues/YYYY-MM-DD-report-type.json` per approved issue. The latter supports several report types on the same date while preserving existing date-only URLs; its suffix must match the report type. Use the original coverage date for backfills. Each issue has a `title`, `summary`, `lead`, and `items` array. Each item has an `id`, `category`, `title`, `summary`, and a `sources` array of objects with `name` and `url`. Reuse the same stable ID when mentioning the same development again.

Run `python3 landscape/build.py` and commit the issue and generated files together. The pull request check verifies that the archive, dated pages, RSS, and JSON are current. Merge into `labs-site` after review. Add a link at the Labs home page after inspecting its current project list.

## Warm sources and cold discovery

Run `python3 landscape/collect.py > candidates.json` from a private environment with `BRAVE_SEARCH_API_KEY` in its environment. The collector searches the warm domains and the independent queries in `queries.txt` over the preceding week. Its report includes per-query counts or failures and merges exact repeated URLs. The editor groups different URLs for the same event and verifies each claim against evidence.

For scheduled intake, run this same command in a private runner and deliver its output to the private review queue. Configure the runner, key, and destination before turning on a schedule. Keep the output and key out of this public repository.

## Weekly editorial format

Lead with a `best_move` that names the most useful next step for a council member. Add timed opportunities using `date`. For each item, record `organization_status` in present tense and add a practical `member_play`. Report confirmed organizational work, use “Observing, No Action” when appropriate, and identify unconfirmed outreach as such. Use the summary for award amounts, qualifying applicants, program location, and key exclusions where relevant. Link directly to the solicitation, application, or organizer.

Prioritize launches, NOFOs, grant and accelerator deadlines, pilot opportunities, and founder or research teams RBIA/RBTC can act on. Follow the deadline table with significant regional developments or funding to watch. Say what is still unconfirmed and what would trigger follow-up. Preserve historical dates and label subsequent corrections.

For Virginia NOFO Briefings, set `report_type` to `nofo`. Current funding opportunities use the `date` field. For anticipated or unreleased solicitations, use the category `Funding watchlist` and a `timing` field (for example, `Forthcoming` or `2027 — TBD`). Both sections render as matching four-column tables.

## Business Formation Briefings

Generate an issue for a publication date using the latest confirmed Mapper snapshot and the seven calendar days ending the day before the issue date:

```sh
python3 landscape/backfill_formations.py /path/to/mapper-formations.json 2026-12-08 2026-12-15
python3 landscape/build.py
```

The source snapshot must cover both the reporting week and the prior week. Backfills are labeled with the source snapshot date. Only verified localities, names, entity types and formation dates are published; no addresses, contacts, filing IDs, or internal recruitment flags. These are registrations, not business openings, and no closure counts are inferred. Review and commit generated issues and pages together. The locality map uses simplified boundaries from the existing Mapper/Crump dataset.

## Membership eligibility

The report generator maintains membership-class eligibility centrally in `REPORT_ELIGIBILITY`: startup briefings are available to all seven membership classes; NOFO briefings are available to Tech Companies, Ecosystem Partners, and Gold, Platinum, and Titanium Partners; business formation briefings are available to Investors, Ecosystem Partners, and Gold, Platinum, and Titanium Partners. Both the archive and the issue header show the same eligibility label. Define eligibility explicitly before labeling a new report type. These are informational labels for the MVP, not authentication or access-control enforcement.

## Latest briefings and archive

The archive landing page shows only the newest Executive Briefing under Latest Executive Briefing, above Latest Briefings. All superseded executive editions move directly to Archive, regardless of age. Other report types stay under Latest Briefings for 30 days and then move to Archive. Archive filters use an inclusive date range and report type. The static generator divides cards relative to the newest published issue for reproducible builds; its local browser script recalculates the rolling 30-day boundary from today's date and moves older cards to the archive without requiring a deployment. The original dated report URLs and feeds remain unchanged.

## Report appearance

The canonical RBIA Labs stylesheet is `/shared/labs-theme.css`, owned and deployed by `membership-explorer/site/shared/labs-theme.css`. The shared Labs Worker also serves `/am2/theme.js` and the favicon; the script synchronizes the `am2-appearance` preference across projects. Reports use the shared RBIA dot-and-line SVG design with editable HTML wordmark text. The symbol is bundled locally so it also works when the Labs Worker is unavailable. Keep report-specific layout in `reports.css` and interactive formation styling in `formations.css`. All future reports inherit these declarations through `build.py`.

The reports Worker ships a byte-for-byte last-known-good copy of the canonical stylesheet in `labs-theme-fallback.css`. It loads that copy first, then loads the canonical CSS and removes the fallback when the canonical sheet successfully loads and declares a compatible brand revision (at least 7). If the canonical stylesheet is older or unreadable, remove it so it cannot override the fallback. This protects reports from a 404, access error, or a failed/out-of-order Labs Worker deployment. The canonical stylesheet is the only design source; do not manually edit the fallback. Banner artwork has its own single design source, `membership-explorer/site/shared/labs-banner.css`, imported by both Labs and Membership Explorer. Mirror that file and `digimountains.png` byte-for-byte alongside the report theme snapshot. The standalone CWA page does not use the Labs banner. Refresh the snapshot from `membership-explorer/site/shared/labs-theme.css` when making branding changes, bump its version in the generator, regenerate the pages, and commit it with the reports. Canonical changes normally propagate as soon as the Labs Worker deploys.

Before deploying changes that depend on a new shared asset, verify the Labs Worker deployment succeeded and that the authenticated CSS URL loads. Deploy report content separately only after running the generator and reviewing all generated pages. Do not use the personal bobbert.com theme.

## Employment Landscape Briefings

Use the reviewed snapshot importer and the private daily history wrapper described
in [jobs/README.md](jobs/README.md). Employment issues use the
`YYYY-MM-DD-employment.json` filename and are eligible for all membership classes.
Source counts remain explicitly partial; the first issue is a baseline, not a
trend or a count of verified vacancies. Publication uses the same build and
Cloudflare deployment workflow as the other report types.

## Monthly Executive Briefing

Refresh the month-to-date Executive Briefing weekly on Tuesdays, after the regular Monday briefings. The first Tuesday of a new month may close out the previous month (when source coverage permits). Each update is a new dated edition; the preceding edition immediately moves to Archive. Prepare the approved synthesis with:

```sh
python3 landscape/executive_view.py 2026-12 2027-01-05
# Review the generated issue, add reviewed executive.highlights, funding_focus, event_focus and actions,
# and verify all claims against the linked source reports before publishing.
python3 landscape/build.py
python3 landscape/check_assets.py
python3 -m unittest discover -s landscape -p test_executive.py
```

The first edition (December 22, 2026) is explicitly month-to-date. The
preparation script creates a new issue with frozen statistics and source links;
it refuses to overwrite an existing issue. Each formation calendar day is
counted once using the most recently published overlapping report, including
a subsequent-month report when available as of publication. The rollup reports
covered days separately from elapsed days. Employment uses the latest published
snapshot collected in the reporting month, never a sum of snapshots.
Startup items are deduplicated by stable ID and retain their newest monthly
mention. Funding uses the latest NOFO briefing published within the month;
its current and watchlist counts describe the report, not live verified status.
National funding pools are not summed with regional or individual award amounts.
Missing reports are identified rather than represented as zero activity.

The expanded executive issue combines all seven report types. It includes the
executive summary, differences from the immediately preceding dated executive issue,
regional economic dashboard, commercialization, funding and investment, policy,
ecosystem engagement, strategic actions and source coverage. QCEW carries forward
the latest available dated observation as of publication (not a weekly jobs count).
Legislative Intelligence carries forward its latest dated report, including its
proposal/status caveats. Events use the latest available inventory and the six
weeks following executive publication; only public Novi calendar listings are
eligible. Do not reproduce staff discussion or infer attendance.

The generator stores statistical snapshots and compares the preceding frozen
edition. Do not infer a formation growth rate from differing coverage, a hiring
trend from changing job-board coverage, or an expired grant from a disappeared
listing. Funding entries use stable IDs; a changed reporting month is labeled.
Editorial takeaways, selected funding and event relevance and strategic actions
must be reviewed against the source issues. Actions are suggestions, not
organizational commitments; use source slugs for each claim. The first expanded
edition replaces the same-day preliminary December 22 issue.

The Executive Briefing inherits the standard theme and archive. When a policy
snapshot is included, eligibility narrows to Ecosystem Partners (the published
Legislative Intelligence class). This label is informational, not authentication.
The expanded issue retains only its safe summary/link in the general RSS and
JSON feeds; the detailed structured payload is intentionally omitted from the
general feed. Do not include private candidate information, raw lobbyist email
or Slack notes. Earlier non-policy executive editions retain their original
eligibility and feed format.
Commit the approved issue and generated pages together as with other reports.

## Region 2 Employment Growth Briefing

This weekly QCEW briefing is distinct from Aggregated Regional Employment
Opportunities. It measures covered jobs at establishments, not vacancies.
The baseline is the December 16, 2026 analysis at
https://bobbert.com/labs/rbtc-jobs_landscape.html; it does not claim a fresh
data check. Publish reviewed dated `YYYY-MM-DD-qcew.json` editions. Refresh
against official BLS files weekly; check all 18 Region 2 localities, own_code=0,
industry_code=10 and size_code=0. Keep four consecutive annual levels and a
separate projection using matching complete quarters, if available. Validate
ownership and industry changes across identical disclosed geography; label
partial coverage and never infer suppressed values. Maintain an explicit source
status, last analysis date, observed periods, and difference note. If no new
data are available, label the edition unchanged only after verification; if
validation fails, retain the last validated observations and label the check
unverified. Never equate an unchanged release with zero weekly hiring.
Use the same membership eligibility as the employment opportunities briefing.

### Monthly QCEW observations

The monthly series is now the primary report, with annual data retained as
context. Load official quarterly industry CSV slices on a network-enabled
runner:

```sh
python3 landscape/qcew_monthly.py landscape/issues/2026-12-22-qcew.json --from-year 2025 --through 2026-06
python3 landscape/build.py
python3 landscape/check_assets.py
```

The initial report backfills Jan 2025–Jun 2026 (18 monthly observations) and
uses exact BLS over-the-year change fields for comparison. When official
downloads are blocked, download the six all-industry CSV slices from BLS and
save to a private folder as YYYY-qN.csv, then use `--csv-dir /path/to/folder`.
The importer refuses to update the issue if any locality is missing or
suppressed, a quarter is malformed, or the current-year period does not
reconcile to the published projection's source sums. Review any revision
against the annual/outlook context before changing those figures. Do not infer
monthly jobs from annual averages. Publish original observed monthly counts,
month-over-month change (not seasonally adjusted), and year-over-year change;
the latest locality table includes all 18 localities. For future editions
check the official QCEW release calendar and explicitly set the last released
quarter-end month; never use the calendar month as the observed period.

### Regional Ecosystem Events

The events report combines reviewed #partner_events Slack entries with active, visible,
non-canceled upcoming listings from Novi. Its issue file contains the reviewed Slack
inventory and the normalized combined event inventory. Matching is conservative: only
a unique exact normalized title and start date in both sources is merged. Ambiguous
matches remain separate for review. The source coverage section distinguishes an
uncollected feed from a successful collection with zero upcoming events.

Refresh an events issue locally with Node.js 20+ using the centralized
https://signage.bobbert.com/api/rbtc-events feed. This is the existing production
read-only feed (up to six events within 60 days). The reports show a six-week
outlook as of the edition date; events further out remain in the source inventory.
No change to the signage project or additional credential is required:

```sh
node landscape/collect_novi_events.mjs landscape/issues/2026-12-22-events.json
python3 landscape/build.py
python3 landscape/check_assets.py
```

The collector retains the existing file if a Novi request fails. A successful refresh
replaces Novi entries but retains the separately reviewed Slack inventory
(`slack_events`, once initialized). Update that inventory when preparing a new
edition. No recurring collection schedule is installed by this change.

### Legislative Intelligence public links

Keep private email provenance in the issue's internal source fields. Put only
reviewed, direct public documents and official or other relevant public
materials in each legislative item's optional `public_links` array (same
`name` and `url` structure as sources). Do not copy newsletter tracking URLs
or publisher identity into those public links. The renderer deliberately uses
only `public_links` for legislative developments, not the private sources.
Omit a link if no reliable direct public destination is available.

## Landscape Reports Admin

The read-only console at `/landscape-reports/admin/` is generated from approved
issues on every normal build. Expand a report to inspect source status, counts,
collection methods, source links and edition history. Weekly edition freshness
is computed in the browser using Eastern calendar days; it is an expected-cadence
indicator, not a confirmed scheduler run. Email-driven reports have no automatic
overdue deadline. No private intake logs, raw email, or Slack content are exported.

The public repository and the existing Worker do not provide an admin-only
authorization boundary. Configure Cloudflare Access for `/landscape-reports/admin*`
before adding any sensitive data or write controls. The current console contains
only public-report provenance and generic source follow-up guidance; it has no
mutation endpoints. The noindex directive is not authentication.

Future instrumentation should record individual attempts, successes, error codes,
record counts, and schedules in an authenticated operations backend. Until then,
unknown collection health must not be interpreted as success or failure.


### Admin freshness and source health

The report registry in `admin_view.py` defines independent freshness policies.
Weekly NOFO, startup, jobs, events and executive editions become Stale after
8 days and Rotten after 16 days. Monthly formation and QCEW editions are
Stale at 32 days and Rotten at 64 days. Legislative Intelligence is as needed
and exempt. Dates are evaluated as Eastern calendar days. Source refresh
timestamps, when available, are shown separately from publication dates.
Live jobs/events will require timestamp-based freshness when those API feeds
are implemented; the current weekly publication policy remains in effect.

Source health describes intended coverage, not publication age. Successful
Novi limited-feed collection is Healthy because the six-week published outlook
is by design. Research-driven NOFO and startup editions can include a reviewed
top-level `source_health` value of `healthy`, `partial`, `failed` or
`unverified`; absent assessments are explicitly Unverified, not failed.
Executive Briefing displays a green Rollup badge. Its expanded dependency inventory
shows the most recent edition actually included from each dependency family, with
individual freshness and source health indicators. The rollup itself is not counted
as a source health warning or an independently healthy report. Legislative Intelligence
is exempt from freshness scoring. No automation schedule
or live API connection is changed by this dashboard policy.

### Source Health monitor

The source table below the report monitor aggregates the latest approved
direct source inventories, including configured jobs adapters even when omitted
from an edition. It merges explicitly configured provider aliases (e.g.,
VIPC and BLS QCEW), research links on the same publisher host, and independent
job boards by endpoint. Each row links to dependent report monitor cards.
Executive Briefing is an indirect rollup, not a separate collector.

Source cadence defaults are independent of report cadence and can be overridden
by stable source key in `source_monitor_config.json`. Current defaults are
weekly for jobs, Novi and research, monthly for Mapper/SCC and QCEW, as-needed
for legislative email, and unscheduled for referral directories and reference
documents. Freshness uses the last recorded successful collection, including
partial results, not the report edition date. Previous approved issues provide
historical successful checks for current sources; a citation or batch snapshot
timestamp by itself does not prove a collection attempt. Missing collection
records are Unverified. Batch-level dates and count limitations remain explicit.

Source rows expand to show provenance, collection dates, counts, and follow-up
notes. Search, report/status filters, and sortable columns operate locally.
No new API calls, collectors, credentials, private emails, or schedules are
introduced; no raw private logs are published.

## Investor Digest

Quarterly edition with planned weekly EDGAR supplements and separate quarterly archive and batch geocoding source
monitoring. The admin report card records archive coverage, publication quarter, geographic match rate, ranked offering coverage, and available locality views. The source registry distinguishes the quarterly archive, planned incremental EDGAR input, Census batch geocoder, SEC schema reference, and the shared TIGERweb boundary asset. Reference assets are unscheduled; the weekly EDGAR input displays Not implemented / Not scheduled until a real collector is installed. No weekly timestamps are inferred from quarterly data. See [capital/README.md](capital/README.md) for the private pipeline.
The first edition combines a historical baseline with quarterly transaction rankings and interactive locality summaries. Prepare and review
a new dated issue from the private data folder:

```sh
python3 landscape/capital/prepare.py --data "$HOME/Documents/ChatGPT/Landscape Reports/capital-data" --date YYYY-MM-DD --output landscape/issues/YYYY-MM-DD-capital.json
python3 landscape/build.py
python3 landscape/check_assets.py
```

Only aggregate statistics and the explicitly selected public SEC offering fields (issuer, industry, city, county, dates, amounts, security type, investor count and filing link) enter the public repository. No addresses or private contacts enter the ranking. Rankings exclude funds, real estate, and unspecified issuers; rank positive in-quarter changes (latest terminal filing as of quarter end minus the prior-quarter cumulative amount, or zero for a new offering) in a uniquely linked chain rooted in a captured initial Form D. Unresolved amendments, conflicting chains and nonpositive or unknown changes are excluded from rankings. Region 2 figures are
county-matched subsets, not estimates of missing records. Quarterly edition and both quarterly source check thresholds are 96/192 days. The latest Investor Digest edition stays on the landing page until superseded, not just 30 days. Weekly supplements will use the same edition URL and independent 8/16-day thresholds once operational. Do not advance source dates for a cached replay. Incremental EDGAR
collection and executive rollup integration remain future work.

### Automation Health and weekly scheduler

The Admin console displays the latest verified scheduler inventory, separate from
source health and report freshness. ChatGPT task schedules are a dated configuration
audit, not a live run feed. Expected dates are computed in the task's time zone;
the private task history and publication status are not exported. Anonymous public
GitHub Actions metadata supplies the SBIR scheduler attempt/success and latest
successful Labs deployment. An unavailable API response stays unverified.

The GitHub scheduler and the guarded Labs dispatch receiver must be installed on
the repository's **default branch (main)**. The scheduler checks out labs-site,
refreshes the public SBA and USAspending snapshots, validates the output, commits
only approved report data and dispatches the Labs deployment on labs-site. It waits
for the deployment of the exact snapshot commit and propagates failures. A source
failure retains last-good data and flags the run after publication. A push conflict
fails rather than overwriting another publisher. The deploy receiver only deploys
labs-site; the personal bobbert.com deploy ignores these two scheduler/receiver
workflow-only changes.

On GitHub, manually dispatch Refresh SBIR/STTR intelligence using main once to
confirm repository permissions, live data access, commit and deployment before
relying on Monday's schedule. Never run the scheduler on labs-site. Report-specific
publication cannot be inferred from the site-wide latest deploy alone.

The jobs-board collector requires an approved source list and publication path;
the Mapper snapshot importer requires a verified automated export; the Investor
Digest needs an incremental EDGAR collector and validation. These remain explicitly
unscheduled instead of being falsely marked automated. Legislative Intelligence
retains reviewed email intake.
