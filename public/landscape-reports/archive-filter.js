// Reclassify existing static report cards against the reader's calendar date.
(() => {
  const latest = document.getElementById('latest-reports');
  const archive = document.getElementById('archived-reports');
  const executive = document.getElementById('executive-reports');
  if (!latest || !archive || !executive) return;
  const from = document.getElementById('archive-from');
  const through = document.getElementById('archive-through');
  const type = document.getElementById('archive-type');
  const clear = document.getElementById('archive-clear');
  const latestEmpty = document.getElementById('latest-empty');
  const empty = document.getElementById('archive-empty');
  const status = document.getElementById('archive-status');
  const executiveEmpty = document.getElementById('executive-empty');
  const all = [...executive.children, ...latest.children, ...archive.children].sort((a, b) => b.dataset.date.localeCompare(a.dataset.date));
  const currentExecutive = all.find(card => card.dataset.type === 'executive');
  const localDate = d => [d.getFullYear(), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-');
  function update() {
    const today = new Date();
    const cutoff = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 30);
    const cutoffISO = localDate(cutoff);
    const previousExecutives = all.filter(card => card.dataset.type === 'executive' && card !== currentExecutive);
    const ordinaryArchiveMax = localDate(new Date(cutoff.getFullYear(), cutoff.getMonth(), cutoff.getDate() - 1));
    // A superseded executive edition can be archived even less than 30 days old.
    const archiveMax = [ordinaryArchiveMax, ...previousExecutives.map(card => card.dataset.date)].sort().at(-1);
    from.max = through.max = archiveMax;
    let latestCount = 0, archivedCount = 0, matches = 0;
    const invalidRange = from.value && through.value && from.value > through.value;
    for (const card of all) {
      const date = card.dataset.date;
      if (card === currentExecutive) {
        executive.append(card);
        card.hidden = false;
        continue;
      }
      const isArchived = card.dataset.type === 'executive' || date < cutoffISO;
      if (isArchived) {
        archive.append(card);
        archivedCount++;
        const match = !invalidRange && (!from.value || date >= from.value) &&
          (!through.value || date <= through.value) && (!type.value || card.dataset.type === type.value);
        card.hidden = !match;
        if (match) matches++;
      } else {
        latest.append(card);
        card.hidden = false;
        latestCount++;
      }
    }
    executiveEmpty.hidden = !!currentExecutive;
    latestEmpty.hidden = latestCount !== 0;
    empty.hidden = archivedCount !== 0;
    if (invalidRange) status.textContent = 'Choose a From date on or before the Through date.';
    else if (!archivedCount) status.textContent = '';
    else if (!matches) status.textContent = 'No archived briefings match these filters.';
    else status.textContent = `Showing ${matches} of ${archivedCount} archived briefing${archivedCount === 1 ? '' : 's'}.`;
  }
  for (const control of [from, through, type]) control.addEventListener('change', update);
  clear.addEventListener('click', () => {
    from.value = through.value = type.value = '';
    update();
  });
  update();
})();
