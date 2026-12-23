(() => {
  const menu = document.getElementById('capital-map-metric');
  const period = document.getElementById('capital-map-period');
  const info = document.getElementById('capital-map-info');
  const coverage = document.getElementById('capital-map-coverage');
  const table = document.getElementById('capital-locality-table');
  const data = document.getElementById('capital-locality-data');
  const paths = [...document.querySelectorAll('.capital-map-report .formation-area')];
  if (!menu || !period || !info || !coverage || !table || !data || !paths.length) return;
  const snapshots = JSON.parse(data.textContent);
  const pathByFips = new Map(paths.map(p => [p.dataset.fips, p]));
  const rowByFips = new Map([...table.rows].map(r => [r.dataset.fips,r]));
  let selected = null;
  function select(path) {
    selected = path;
    info.textContent = path.dataset.info;
    paths.forEach(p => p.setAttribute('aria-pressed', String(p === path)));
  }
  function shade() {
    for (const p of paths) {
      for (let i=0;i<=4;i++) p.classList.remove('level-'+i);
      p.classList.add('level-'+(menu.value==='count'?p.dataset.countLevel:p.dataset.dollarLevel));
    }
  }
  function updatePeriod() {
    const snapshot = snapshots[period.value];
    if (!snapshot) return;
    coverage.textContent = 'Coverage: '+snapshot.coverage+'.';
    for (const r of snapshot.rows) {
      const p=pathByFips.get(r.fips), tr=rowByFips.get(r.fips);
      p.dataset.info=r.info;
      p.dataset.countLevel=String(r.countLevel);
      p.dataset.dollarLevel=String(r.dollarLevel);
      p.setAttribute('aria-label',r.info);
      p.querySelector('title').textContent=r.info;
      r.cells.forEach((v,i)=>tr.cells[i+1].textContent=String(v));
      table.append(tr);
    }
    shade();
    if (selected) select(selected);
  }
  menu.addEventListener('change',shade);
  period.addEventListener('change',updatePeriod);
  for (const p of paths) {
    p.setAttribute('aria-pressed','false');
    p.addEventListener('click',()=>select(p));
    p.addEventListener('focus',()=>select(p));
    p.addEventListener('keydown', e => {if(e.key==='Enter'||e.key===' '){e.preventDefault();select(p)}});
  }
  updatePeriod();
})();
