(() => {
  const table = document.getElementById('sbir-awards');
  if (!table) return;
  const form = ['sbir-search','sbir-scope','sbir-phase'].map(id=>document.getElementById(id));
  const rows = [...table.tBodies[0].rows];
  const update = () => {
    const [query,scope,phase] = form.map(x=>x.value);
    const terms=query.toLowerCase().trim().split(/\s+/).filter(Boolean);
    let shown=0;
    for(const row of rows) {
      const match=(!scope||row.dataset.scope===scope)&&(!phase||row.dataset.phase===phase)
        &&terms.every(term=>row.textContent.toLowerCase().includes(term));
      row.hidden=!match;
      if(match) shown++;
    }
    document.getElementById('sbir-count').textContent=shown+' of '+rows.length+' award records';
  };
  form.forEach(x=>x.addEventListener('input',update)); update();
})();
