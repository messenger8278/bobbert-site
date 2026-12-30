"""Public-safe scheduler inventory. Configuration is not execution evidence."""
from html import escape

# Task schedules confirmed by the account automation inventory on 2026-12-24.
# No task IDs, prompts, private destinations or logs are exported.
AUDIT_DATE = "2026-12-24"
TASKS = [
    ("nofo", "NOFO Briefing", "ChatGPT task", "Monday · 8:00 a.m. ET", "scheduled", "Editorial research; task execution and publication are not connected to Admin."),
    ("startup", "Startup Briefing", "ChatGPT task", "Monday · 7:00 a.m. CT", "scheduled", "Editorial research; task execution and publication are not connected to Admin."),
    ("formations", "Business Formation Briefing", "Mapper snapshot / importer", "Not scheduled", "blocked", "Requires an approved current Mapper export and unattended import path."),
    ("sbir", "SBIR | STTR Tracker + weekly digest", "GitHub Actions", "Monday · 13:30 UTC", "github", "Public SBA and USAspending collection, build, checks and deployment."),
    ("ip", "Translation and Commercialization Activity Digest", "GitHub Actions", "Monday · 15:30 UTC", "github", "Weekly NIH/NSF and shared award snapshots; USPTO runs when its API key is configured. Check source health separately; historical imports remain manual."),
    ("capital", "Investor Digest", "SEC archive / private pipeline", "Not scheduled", "blocked", "Quarterly archive preparation exists; incremental EDGAR collector and scheduler are not implemented."),
    ("employment", "Aggregated Regional Employment Opportunities", "Python collector / importer", "Not scheduled", "blocked", "Collection scripts exist; source reuse permission and approved publication path are required."),
    ("qcew", "Jobs Report | Region 2", "ChatGPT task", "Monday · 9:00 a.m. ET", "scheduled", "BLS checks require release and reconciliation validation; task execution and publication are not connected to Admin."),
    ("events", "Regional Ecosystem Events", "ChatGPT task", "Monday · 8:00 a.m. ET", "scheduled", "Novi intake plus reviewed Slack inventory; task execution and publication are not connected to Admin."),
    ("legislative", "Legislative Intelligence", "Manual email intake", "As needed", "manual", "Reviewed email input is intentional; no recurring execution expected."),
    ("executive", "Executive Briefing", "ChatGPT task", "Tuesday · 3:00 p.m. ET", "scheduled", "Rollup follows weekly briefings; task execution and publication are not connected to Admin."),
]

def render_automation_monitor():
    rows = []
    for kind, name, method, cadence, state, note in TASKS:
        label, tone = {"scheduled": ("Schedule confirmed", "neutral"), "github": ("Checking scheduler", "neutral"),
                       "blocked": ("Not scheduled", "warning"), "manual": ("Manual by design", "neutral")}[state]
        live = f' id="admin-automation-{kind}" data-workflow="landscape-{kind}.yml" data-utc-hour="{13 if kind=="sbir" else 15}" data-utc-minute="30"' if state == "github" else ""
        next_run = "See live scheduler" if state == "github" else ("Per schedule" if state == "scheduled" else "—")
        scheduled = {"nofo": (1,8,"America/New_York"), "startup": (1,7,"America/Chicago"),
                     "qcew": (1,9,"America/New_York"), "events": (1,8,"America/New_York"),
                     "executive": (2,15,"America/New_York")}
        if state == "scheduled":
            weekday,hour,zone = scheduled[kind]
            live += f' data-weekday="{weekday}" data-hour="{hour}" data-zone="{zone}"'
        unknown = "Not synced" if state == "scheduled" else "Not recorded"
        diagnostics = '<small><a class="automation-diagnostics" hidden>Latest run diagnostics</a></small>' if state=="github" else ""
        rows.append(f'<tr{live}><th scope="row"><a href="#admin-report-{kind}">{escape(name)}</a><small>{escape(method)}</small></th>'
                    f'<td><span class="admin-badge {tone} automation-status">{label}</span></td>'
                    f'<td>{escape(cadence)}<small class="automation-next">{next_run}</small></td>'
                    f'<td class="automation-attempt">{unknown}</td><td class="automation-success">{unknown}</td>'
                    f'<td>{escape(note)}{diagnostics}</td></tr>')
    return ('<section class="admin-automation" aria-labelledby="automation-heading">'
            '<div class="admin-toolbar"><h2 id="automation-heading">Automation Health</h2>'
            '<a href="https://github.com/messenger8278/bobbert-site/actions">GitHub Actions history</a></div>'
            '<p class="admin-notice">Scheduler configuration, execution and publication are separate from report and source freshness. '
            f'ChatGPT task schedules were verified {AUDIT_DATE}; their run history is not synced to this public console. '
            'GitHub status is checked on page load from the public Actions API; an unavailable response is not evidence of failure or success. Latest run diagnostics link to a compact job summary and 90-day sanitized JSONL artifact when recorded.</p>'
            '<div class="admin-metrics automation-metrics"><div><small>ChatGPT schedules confirmed</small><strong>5</strong></div>'
            '<div><small>GitHub pipelines healthy / monitored</small><strong id="automation-github-state">Checking 2</strong></div>'
            '<div><small>Unscheduled pipelines</small><strong>3</strong></div>'
            '<div><small>Last successful Labs deploy</small><strong id="automation-deploy">Not checked</strong><small><a id="automation-deploy-diagnostics" hidden>Deploy diagnostics</a></small></div></div>'
            '<p class="admin-notice" id="automation-deploy-note">Deployment is site-wide, not proof of an individual report refresh.</p>'
            '<div class="table-scroll" tabindex="0" role="region" aria-label="Automation health"><table><thead><tr>'
            '<th>Report / mechanism</th><th>Scheduler status</th><th>Cadence / next run</th><th>Last attempt</th>'
            '<th>Last successful run</th><th>Manual intervention / follow-up</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody></table></div></section>')
