function easternDay(now = new Date()) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-US', {timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now).map(p => [p.type,p.value]));
  return parts.year + '-' + parts.month + '-' + parts.day;
}
function freshness(date, stale, rotten, inclusive, today) {
  if (!stale || !rotten) return {label:'As needed',tone:'neutral',age:null};
  const age = (Date.parse(today + 'T00:00:00Z') - Date.parse(date + 'T00:00:00Z')) / 86400000;
  if (!Number.isFinite(age) || age < 0) return {label:'Unverified',tone:'neutral',age:null};
  const crossed = limit => inclusive ? age >= limit : age > limit;
  return {label: crossed(rotten) ? 'Rotten' : crossed(stale) ? 'Stale' : 'Fresh',
          tone: crossed(rotten) ? 'bad' : crossed(stale) ? 'warning' : 'good', age};
}
function dependencyHealth(deps) {
  if (deps.some(d => d.freshness === 'Stale' || d.freshness === 'Rotten' ||
      ['partial','dependency_warning','failed','error','not_collected','not_run','feed_required','permission_required','needs_review','baseline'].includes(d.health))) return 'dependency_warning';
  return deps.length && deps.every(d => d.health === 'healthy' && d.freshness === 'Fresh') ? 'healthy' : 'unverified';
}
if (typeof module !== 'undefined' && module.exports) module.exports = {easternDay,freshness,dependencyHealth};
if (typeof document !== 'undefined') {
  const reports = [...document.querySelectorAll('.admin-report')];
  const today = easternDay();
  function updateFreshness(el) {
    const result = freshness(el.dataset.date,Number(el.dataset.stale),Number(el.dataset.rotten),el.dataset.inclusive === '1',today);
    const badge = el.querySelector('.admin-freshness');
    if (el.dataset.date || !Number(el.dataset.stale)) {
      badge.textContent = result.label;
      badge.className = 'admin-freshness admin-badge ' + result.tone;
    }
    const age = el.querySelector('.admin-age');
    if (age) age.textContent = result.age === null ? '' : result.age + (result.age === 1 ? ' day old' : ' days old');
    return result;
  }
  let freshWarnings = 0, healthy = 0, sourceWarnings = 0;
  for (const report of reports) {
    const result = updateFreshness(report);
    if (['Stale','Rotten'].includes(result.label)) freshWarnings++;
    if (report.dataset.kind === 'executive') {
      const deps = [...report.querySelectorAll('.admin-dependency')].map(el => ({health:el.dataset.health,freshness:updateFreshness(el).label}));
      const status = dependencyHealth(deps.filter(d => d.health !== 'as_needed'));
      const badge = report.querySelector('.admin-health .admin-badge');
      badge.textContent = {dependency_warning:'Dependency warning',healthy:'Healthy',unverified:'Unverified'}[status];
      report.dataset.health = status;
      report.dataset.tone = status === 'dependency_warning' ? 'warning' : status === 'healthy' ? 'good' : 'neutral';
      badge.className = 'admin-badge ' + report.dataset.tone;
    }
    if (report.dataset.health === 'healthy') healthy++;
    if (['warning','bad'].includes(report.dataset.tone)) sourceWarnings++;
  }
  document.querySelector('#admin-freshness-count').textContent = freshWarnings;
  document.querySelector('#admin-healthy-count').textContent = healthy;
  document.querySelector('#admin-source-count').textContent = sourceWarnings;
  document.querySelector('#admin-expand').addEventListener('click', () => reports.forEach(r => r.open = true));
  document.querySelector('#admin-collapse').addEventListener('click', () => reports.forEach(r => r.open = false));
}
