# Landscape Reports

This belongs on the `labs-site` branch of `messenger8278/bobbert-site`. The generated files live under `public/landscape-reports`. The branch's existing Cloudflare deployment serves them at `/landscape-reports/`.

## Review and publish

Keep unpublished candidates in a private Sheet or another private workspace. The repository is public. Source registry entries can be maintained in a private Sheet and exported to `sources.csv` when approved for publication.

Create one `landscape/issues/YYYY-MM-DD.json` per approved issue. Use the original coverage date for backfills. Each issue has a `title`, `summary`, `lead`, and `items` array. Each item has an `id`, `category`, `title`, `summary`, and a `sources` array of objects with `name` and `url`. Reuse the same stable ID when mentioning the same development again.

Run `python3 landscape/build.py` and commit the issue and generated files together. The pull request check verifies that the archive, dated pages, RSS, and JSON are current. Merge into `labs-site` after review. Add a link at the Labs home page after inspecting its current project list.

## Warm sources and cold discovery

Run `python3 landscape/collect.py > candidates.json` from a private environment with `BRAVE_SEARCH_API_KEY` in its environment. The collector searches the warm domains and the independent queries in `queries.txt` over the preceding week. Its report includes per-query counts or failures and merges exact repeated URLs. The editor groups different URLs for the same event and verifies each claim against evidence.

For scheduled intake, run this same command in a private runner and deliver its output to the private review queue. Configure the runner, key, and destination before turning on a schedule. Keep the output and key out of this public repository.
