(() => {
  const menu = document.getElementById('capital-map-metric');
  const info = document.getElementById('capital-map-info');
  const paths = [...document.querySelectorAll('.capital-map-report .formation-area')];
  if (!menu || !info || !paths.length) return;
  function select(path) {
    info.textContent = path.dataset.info;
    paths.forEach(p => p.setAttribute('aria-pressed', String(p === path)));
  }
  menu.addEventListener('change', () => {
    for (const p of paths) {
      for (let i=0;i<=4;i++) p.classList.remove('level-'+i);
      p.classList.add('level-'+(menu.value==='count'?p.dataset.countLevel:p.dataset.dollarLevel));
    }
  });
  for (const p of paths) {
    p.setAttribute('aria-pressed','false');
    p.addEventListener('click',()=>select(p));
    p.addEventListener('focus',()=>select(p));
    p.addEventListener('keydown', e => {if(e.key==='Enter'||e.key===' '){e.preventDefault();select(p)}});
  }
})();
