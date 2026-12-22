(() => {
  const locality=document.querySelector('#formation-locality');
  if (!locality) return;
  const type=document.querySelector('#formation-type'), search=document.querySelector('#formation-search');
  const rows=[...document.querySelectorAll('.formation-table tbody tr')];
  const paths=[...document.querySelectorAll('.formation-area')];
  const results=document.querySelector('#formation-results');
  function filter(){
    const query=search.value.trim().toLocaleLowerCase();
    let n=0;
    for(const row of rows){
      const match=(!locality.value||row.dataset.locality===locality.value)&&(!type.value||row.dataset.type===type.value)&&(!query||row.cells[0].textContent.toLocaleLowerCase().includes(query));
      row.hidden=!match;
      if(match)n++;
    }
    for(const path of paths)path.setAttribute('aria-pressed',String(path.dataset.locality===locality.value));
    results.textContent=n+' registration'+(n===1?'':'s')+' shown';
  }
  function pick(p){locality.value=locality.value===p.dataset.locality?'':p.dataset.locality;filter();}
  for(const p of paths){p.addEventListener('click',()=>pick(p));p.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();pick(p);}});}
  locality.addEventListener('change',filter);
  type.addEventListener('change',filter);
  search.addEventListener('input',filter);
  document.querySelector('#formation-reset').addEventListener('click',()=>{locality.value='';type.value='';search.value='';filter();});
  filter();
})();
