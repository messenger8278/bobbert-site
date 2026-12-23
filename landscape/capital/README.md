# Capital Intelligence — source proof

This first milestone collects five years (20 published quarters) of official SEC
Form D ZIP archives, using the download links on the SEC index. It produces a
private filing-level JSONL research dataset and an aggregate JSON audit. It does
not publish a report or change the existing site.

From the bobbert-site repository:

```sh
python3 landscape/capital/form_d.py --output "$HOME/Documents/ChatGPT/Landscape Reports/capital-data"
```

Run again with `--offline` to reproduce the audit from cached ZIP files. Use
`--since 2026Q3 --through 2026Q3` to test a single quarter before the full download.
The default period is 2021Q4–2026Q3, as of December 23, 2026. The SEC quarterly
release lags; the audit does not claim current month coverage.

The output is external to the public Git repository. Keep filing-level records
private for research (they include issuer street addresses). Do not commit raw
archives or private data. The collector aborts for missing archives, malformed
schemas, conflicting accession records or missing offering joins.

The SEC primary issuer's reported state is used, not state of incorporation.
Region 2 totals require a separately reviewed accession-to-county FIPS CSV
(`--counties file.csv`); do not infer county or independent city from postal city.
Partial county matching produces a clearly identified subset, never a full regional
total. The audit shows the match coverage. The 18 localities match the QCEW report.

Initial notices (Form D) are the only dollar records summed. Amendments (Form D/A)
are counted but retained separately to avoid summing cumulative amounts.
This is an initial-filing snapshot, not a true capital-flow series. Missing or
indefinite dollar values remain null, investor identities are not inferred, and
real estate and pooled investment funds are classified separately. Other issuers
are not automatically venture-backed or technology businesses.

Next: inspect counts and sectors, establish verified Region 2 address matching,
then implement amendment-chain accounting and a reviewed monthly aggregate report.
Register quarterly archive coverage and a separate monthly EDGAR incremental source
in the source-health dashboard before scheduling. Do not mark a cached replay
as a successful fresh network collection.
