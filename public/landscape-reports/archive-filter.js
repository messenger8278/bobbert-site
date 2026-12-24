// Reclassify report cards against the reader's calendar date and show archive results only after a search.
(() => {
  const latest = document.getElementById('latest-reports');
  const archive = document.getElementById('archived-reports');
  const executive = document.getElementById('executive-reports');
  const events = document.getElementById('event-reports');
  if (!latest || !archive || !executive || !events) return;
  const query = document.getElementById('archive-query');
  const from = document.getElementById('archive-from');
  const through = document.getElementById('archive-through');
  const type = document.getElementById('archive-type');
  const clear = document.getElementById('archive-clear');
  const latestEmpty = document.getElementById('latest-empty');
  const empty = document.getElementById('archive-empty');
  const status = document.getElementById('archive-status');
  const executiveEmpty = document.getElementById('executive-empty');
  const eventsEmpty = document.getElementById('events-empty');
  const all = [...executive.children, ...events.children, ...latest.children, ...archive.children].sort((a, b) => b.dataset.date.localeCompare(a.dataset.date));
  const executiveTypes = new Set(['executive', 'legislative']);
  const currentExecutives = new Set([...executiveTypes].map(kind => all.find(card => card.dataset.type === kind)).filter(Boolean));
  const currentEvent = all.find(card => card.dataset.type === 'events');
  const currentIp = all.find(card => card.dataset.type === 'ip');
  const currentSbir = all.find(card => card.dataset.type === 'sbir');
  const currentCapital = all.find(card => card.dataset.type === 'capital');
  const localDate = d => [d.getFullYear(), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-');
  function update() {
    const today = new Date();
    const cutoff = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 30);
    const cutoffISO = localDate(cutoff);
    const previousDedicated = all.filter(card => (executiveTypes.has(card.dataset.type) && !currentExecutives.has(card)) || (card.dataset.type === 'events' && card !== currentEvent) || (card.dataset.type === 'capital' && card !== currentCapital) || (card.dataset.type === 'sbir' && card !== currentSbir) || (card.dataset.type === 'ip' && card !== currentIp));
    const ordinaryArchiveMax = localDate(new Date(cutoff.getFullYear(), cutoff.getMonth(), cutoff.getDate() - 1));
    const archiveMax = [ordinaryArchiveMax, ...previousDedicated.map(card => card.dataset.date)].sort().at(-1);
    from.max = through.max = archiveMax;
    const terms = query.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const searching = !!(terms.length || from.value || through.value || type.value);
    let latestCount = 0, archivedCount = 0, matches = 0;
    const invalidRange = from.value && through.value && from.value > through.value;
    for (const card of all) {
      const date = card.dataset.date;
      if (currentExecutives.has(card)) {
        executive.append(card);
        card.hidden = false;
        continue;
      }
      if (card === currentEvent) {
        events.append(card);
        card.hidden = false;
        continue;
      }
      const isArchived = card.dataset.type !== 'sbir-tracker' && card !== currentCapital && card !== currentSbir && card !== currentIp && (executiveTypes.has(card.dataset.type) || card.dataset.type === 'events' || card.dataset.type === 'capital' || card.dataset.type === 'sbir' || card.dataset.type === 'ip' || date < cutoffISO);
      if (isArchived) {
        archive.append(card);
        archivedCount++;
        const haystack = (card.textContent + ' ' + date).toLowerCase();
        const match = searching && !invalidRange && terms.every(term => haystack.includes(term)) &&
          (!from.value || date >= from.value) && (!through.value || date <= through.value) &&
          (!type.value || card.dataset.type === type.value);
        card.hidden = !match;
        if (match) matches++;
      } else {
        latest.append(card);
        card.hidden = false;
        latestCount++;
      }
    }
    executiveEmpty.hidden = currentExecutives.size !== 0;
    eventsEmpty.hidden = !!currentEvent;
    latestEmpty.hidden = latestCount !== 0;
    archive.hidden = !matches;
    empty.hidden = archivedCount !== 0;
    if (invalidRange) status.textContent = 'Choose a From date on or before the Through date.';
    else if (!archivedCount) status.textContent = '';
    else if (!searching) status.textContent = `${archivedCount} archived briefing${archivedCount === 1 ? '' : 's'} available. Enter a search or select a filter to view results.`;
    else if (!matches) status.textContent = 'No archived briefings match these filters.';
    else status.textContent = `Showing ${matches} of ${archivedCount} archived briefing${archivedCount === 1 ? '' : 's'}.`;
  }
  query.addEventListener('input', update);
  for (const control of [from, through, type]) control.addEventListener('change', update);
  clear.addEventListener('click', () => {
    query.value = from.value = through.value = type.value = '';
    update();
  });
  update();
})();
