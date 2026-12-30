# Landscape Reports diagnostic protocol (schema v1)

**Operations objective:** use no LLM tokens during ordinary collection, validation,
publication, retry, and monitoring. An operator or AI should read the shortest
diagnostic summary before opening a full log or a source dataset.

## Where to look

1. Admin → Automation Health → **Latest run diagnostics** for the report.
2. Read the GitHub Actions job summary first (one terminal record per source and
   stage, retry counts, failing response counts, and source-code frame locations).
3. If more detail is necessary, download the sanitized JSONL artifact from that
   run. GitHub authentication may be required for artifact download:

       gh run download RUN_ID --name landscape-diagnostics-RUN_ID-ATTEMPT --dir /tmp/landscape-diagnostics-RUN_ID

   Use the exact run ID and attempt from Actions. Read `landscape-diagnostics.jsonl`
   rather than the full issue HTML or entire upstream dataset. The summary includes
   the checked-out source revision and linked deployment run ID. Artifacts request
   90-day retention; GitHub repository limits may shorten it.

If a workflow fails before checkout or diagnostic initialization, the Actions
step status is authoritative; there is no fabricated diagnostic artifact.

## Standard records

JSONL (one JSON object per line), version, UTC time, report, run and attempt,
source checkout revision, event kind, source/stage ID, stable status, error code,
and allowlisted numeric/date facts:

- `source`: terminal collection outcome, counts, retained count, last success,
  source date window, duration.
- `page`: expected versus received counts, offset or page, date window.
- `retry`: transient error code, attempt, HTTP status if applicable.
- `trace`: up to six approved source-file basename, line and function frames.
- `stage`: start, terminal outcome, exit code, duration, deployment run ID.
- `run`: workflow status through the summary step (artifact upload has its own
  Actions step outcome).

Statuses include success, failed, blocked, retry, partial, unchanged and skipped.
Missing USPTO credentials are **blocked**, not a failed HTTP request. A failed
source can legitimately coexist with a successful publication of retained data.
The source gate remains a separate workflow failure when required sources fail.

Known validation errors receive codes and numerical context (e.g.
NSF_COUNT_MISMATCH). Unknown errors are categorized by exception type
(HTTP_ERROR, NETWORK_ERROR, SCHEMA_ERROR, VALIDATION_FAILED, IO_ERROR,
UNEXPECTED_ERROR) and include sanitized stack frames. No raw request or response
bodies, URLs with query parameters, credentials, keys, command arguments,
exception messages, filesystem paths, personal details, or environment values
are stored in structured logs. GitHub's ordinary execution logs are separate;
do not copy raw logs into the public site or the diagnostic artifact.

## Adoption and extension

The two scheduled data workflows (IP and SBIR) and Labs build/deployment
workflow emit structured diagnostics. Other report collectors can opt in without
changing the scheduler or report content:

    LANDSCAPE_DIAGNOSTICS_REPORT=qcew python3 landscape/diagnostics.py run --stage collect -- python3 landscape/qcew_monthly.py <existing arguments>

Local wrapper calls write to ~/.cache/rbia-landscape/diagnostics by default and
prune matching diagnostic files older than 90 days when invoked. For an explicit
path set LANDSCAPE_DIAGNOSTICS_FILE. Direct collector calls without this variable
do not create a log. Tasks hosted outside GitHub Actions (editorial ChatGPT tasks,
manual import/email intake) are not automatically connected to this system. Use
the same logger when migrating them to deterministic execution; never claim run
telemetry that was not recorded.

Use `diagnostics.emit` for controlled structured events, `DiagnosticError` for
known integrity exceptions and `failure` to record safe diagnostics before
retaining data. The retry helper retries idempotent read/search calls only,
at most three attempts, bounded exponential backoff and numeric Retry-After.
It does not retry bad credentials, permanent client errors, invalid data,
publishing, or other side effects. Do not add automatic retries for commands
that may already have committed a change.

Fixture/test processes must not inherit production log paths. The stage wrapper
isolates test subprocesses. Use temporary paths when exercising diagnostic code.
