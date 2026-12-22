// Remove the last-known-good CSS only after the canonical Labs stylesheet loads.
// Keep the fallback if the other Worker is unavailable or serves an invalid response.
document.addEventListener('load', event => {
  const canonical = event.target;
  if (canonical.id !== 'labs-theme-canonical') return;
  try {
    if (canonical.sheet && canonical.sheet.cssRules.length > 0) {
      document.getElementById('labs-theme-fallback')?.remove();
    }
  } catch {
    // A blocked stylesheet is not a reason to remove the known-good copy.
  }
}, true);
