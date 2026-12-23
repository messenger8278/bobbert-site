(() => {
  const reports = [...document.querySelectorAll('.admin-report')];
  // Compare calendar days, not local-midnight elapsed hours (DST safe).
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-US', {timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).map(p => [p.type,p.value]));
  const day = parts.year + '-' + parts.month + '-' + parts.day;
  const today = Date.parse(day + 'T00:00:00Z');
  for (const report of reports) {
    const interval = Number(report.dataset.interval);
    const age = (today - Date.parse(report.dataset.date + 'T00:00:00Z')) / 86400000;
    if (interval && age > interval) report.querySelector('.admin-freshness').textContent = 'Edition overdue';
  }
  document.querySelector('#admin-expand').addEventListener('click', () => reports.forEach(r => r.open = true));
  document.querySelector('#admin-collapse').addEventListener('click', () => reports.forEach(r => r.open = false));
})();
