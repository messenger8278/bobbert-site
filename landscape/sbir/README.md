# SBIR/STTR regional intelligence MVP

- Permanent tracker: `/landscape-reports/sbir/`.
- Weekly digest: `YYYY-MM-DD-sbir`, dated to Monday of the reporting week, with actual as-of date in the edition.
- The first successful load establishes a baseline without implying that historical awards are new.
- Subsequent weekly checks identify new and materially changed source records. An unchanged upstream archive retains the prior baseline. A failed check retains last good records and publishes a warning.
- Regional company awards require an exact Virginia Census county match; external STTR awards have a separately flagged exact named-institution match. Neither an STTR institution name nor a PI name confirms a campus or independent affiliation. External award values never count toward regional award dollars.
- Calendar quarters use proposal award dates (reported contract start). FY-only records potentially in the window are labeled separately, excluded from calendar-quarter aggregates.
- The statewide raw CSV and street addresses are not stored in the repo. PI names only, no personal contact information. Company identity uses UEI, DUNS, or normalized name and state; SCC and RBTC/RAMP matches, researcher enrichment and supplemental federal feeds are not implemented yet.
- Published snapshots are limited to rolling 24 months of dated records; weekly digest archives preserve the historical reporting record.

## Initialize or refresh

From the repository root:

```sh
python3 landscape/sbir_collect.py
python3 landscape/build.py
python3 landscape/check_assets.py
python3 -m unittest discover -s landscape -p test_sbir.py
```

An official bulk CSV downloaded via the [SBA award page](https://www.sbir.gov/awards/) may be passed using `--csv /path/to/award_data_no_abstract.csv`. Network access is still required for Census batch geocoding. Check the output status; a failed fetch is not a successful zero-award result. Do not commit raw federal data.

The GitHub Actions workflow `Refresh SBIR/STTR intelligence` is scheduled Mondays at 13:30 UTC and supports manual dispatch. It commits the updated snapshots and explicitly dispatches the existing deploy workflow (the GitHub token's own push does not trigger another push workflow). The repository must allow Actions write access and workflow dispatch, and its default branch must contain this workflow. Concurrent changes cause a normal non-fast-forward push failure rather than overwrite. GitHub Actions execution, live source access and the production deployment must be verified on first run.
