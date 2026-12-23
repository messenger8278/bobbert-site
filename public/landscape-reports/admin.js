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
function sourceFreshness(date, stale, rotten, inclusive, today) {
  if (stale < 0) return {label:'Not scheduled',tone:'neutral',age:null};
  return freshness(date,stale,rotten,inclusive,today);
}
function sourceAttention(healthTone, fresh) {
  return ['warning','bad'].includes(healthTone) || ['Stale','Rotten'].includes(fresh);
}
if (typeof module !== 'undefined' && module.exports) module.exports = {easternDay,freshness,dependencyHealth,sourceFreshness,sourceAttention};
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
      // Keep dependency details visible, without counting the rollup itself as a warning.
      for (const dep of report.querySelectorAll('.admin-dependency')) updateFreshness(dep);
    }
    if (report.dataset.health === 'healthy') healthy++;
    if (['warning','bad'].includes(report.dataset.tone)) sourceWarnings++;
  }
  document.querySelector('#admin-freshness-count').textContent = freshWarnings;
  document.querySelector('#admin-healthy-count').textContent = healthy;
  document.querySelector('#admin-source-count').textContent = sourceWarnings;
  document.querySelector('#admin-expand').addEventListener('click', () => reports.forEach(r => r.open = true));
  document.querySelector('#admin-collapse').addEventListener('click', () => reports.forEach(r => r.open = false));
  const sourceRows = [...document.querySelectorAll('.admin-source-row')];
  const tbody = document.querySelector('#admin-source-rows');
  const freshnessOrder = {'Rotten':0,'Stale':1,'Unverified':2,'Fresh':3,'As needed':4,'Not scheduled':5};
  const healthOrder = {bad:0,warning:1,neutral:2,good:3};
  for (const row of sourceRows) {
    const result = sourceFreshness(row.dataset.date,Number(row.dataset.stale),Number(row.dataset.rotten),row.dataset.inclusive === '1',today);
    const badge = row.querySelector('.admin-freshness');
    badge.textContent = result.label;
    badge.className = 'admin-freshness admin-badge ' + result.tone;
    row.dataset.freshness = result.label;
    row.querySelector('.admin-age').textContent = result.age === null ? '' : result.age + (result.age === 1 ? ' day since collection' : ' days since collection');
  }
  const query = document.querySelector('#admin-source-query');
  const reportFilter = document.querySelector('#admin-source-report');
  const statusFilter = document.querySelector('#admin-source-filter');
  let sortKey = 'name', ascending = true;
  function sortValue(row,key) {
    if (key === 'freshness') return freshnessOrder[row.dataset.freshness] ?? 9;
    if (key === 'health') return healthOrder[row.dataset.tone] ?? 9;
    if (key === 'reports') return row.lastElementChild.textContent.trim().toLowerCase();
    return (row.dataset[key] || '').toLowerCase();
  }
  function renderSources() {
    const search = query.value.trim().toLowerCase();
    const filter = statusFilter.value;
    const rows = sourceRows.slice().sort((a,b) => {
      const x=sortValue(a,sortKey), y=sortValue(b,sortKey);
      const compare = typeof x === 'number' ? x-y : x.localeCompare(y);
      return (ascending ? compare : -compare) || a.dataset.name.localeCompare(b.dataset.name);
    });
    let visible=0;
    for (const row of rows) {
      const match = (!search || row.textContent.toLowerCase().includes(search)) &&
        (!reportFilter.value || row.dataset.reports.split(' ').includes(reportFilter.value)) &&
        (filter === 'all' || (filter === 'attention' && sourceAttention(row.dataset.tone,row.dataset.freshness)) ||
         (filter === 'fresh' && row.dataset.freshness === 'Fresh') ||
         (filter === 'unverified' && (row.dataset.freshness === 'Unverified' || row.dataset.health === 'unverified')));
      row.hidden = !match;
      if (match) visible++;
      tbody.appendChild(row);
    }
    document.querySelector('#admin-source-results').textContent = visible + ' of ' + sourceRows.length + ' sources';
    document.querySelector('#admin-source-empty').hidden = visible !== 0;
  }
  query.addEventListener('input',renderSources);
  reportFilter.addEventListener('change',renderSources);
  statusFilter.addEventListener('change',renderSources);
  for (const button of document.querySelectorAll('[data-source-sort]')) {
    button.addEventListener('click',() => {
      const key=button.dataset.sourceSort;
      if (sortKey === key) ascending = !ascending;
      else {sortKey=key; ascending=true;}
      for (const b of document.querySelectorAll('[data-source-sort]')) {
        const active=b.dataset.sourceSort===sortKey;
        b.closest('th').setAttribute('aria-sort',active?(ascending?'ascending':'descending'):'none');
        b.querySelector('span').textContent = active?(ascending?' ↑':' ↓'):' ↕';
      }
      renderSources();
    });
  }
  for (const link of document.querySelectorAll('.admin-report-link')) {
    link.addEventListener('click',() => {
      const report=document.getElementById(link.getAttribute('href').slice(1));
      if (report) report.open=true;
    });
  }
  renderSources();
}
