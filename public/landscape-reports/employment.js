(() => {
  const filters = document.getElementById('employment-filters');
  const postings = document.getElementById('employment-postings');
  if (!filters || !postings) return;
  const search = document.getElementById('employment-search');
  const locality = document.getElementById('employment-locality');
  const source = document.getElementById('employment-source');
  const reset = document.getElementById('employment-reset');
  const status = document.getElementById('employment-results');
  const rows = [...postings.rows];
  function update() {
    const query = search.value.trim().toLowerCase();
    let matches = 0;
    for (const row of rows) {
      const match = (!query || row.textContent.toLowerCase().includes(query)) &&
        (!locality.value || row.dataset.locality === locality.value) &&
        (!source.value || row.dataset.sources.split(' ').includes(source.value));
      row.hidden = !match;
      if (match) matches++;
    }
    status.textContent = matches ? `Showing ${matches} of ${rows.length} postings.` : 'No postings match these filters.';
  }
  search.addEventListener('input', update);
  locality.addEventListener('change', update);
  source.addEventListener('change', update);
  reset.addEventListener('click', () => {
    search.value = locality.value = source.value = '';
    update();
  });
  filters.hidden = false;
  update();
})();
