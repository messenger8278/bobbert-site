// Use the same origin-wide preference as the other Labs pages.
(() => {
  const button = document.querySelector('.theme-toggle');
  const systemTheme = window.matchMedia('(prefers-color-scheme: dark)');
  const storageKey = 'bobbert-theme';
  let savedTheme;
  try { savedTheme = localStorage.getItem(storageKey); } catch (error) {}
  let manualTheme = savedTheme === 'light' || savedTheme === 'dark';

  function applyTheme(theme) {
    const dark = theme === 'dark';
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    button.textContent = dark ? 'Light mode' : 'Dark mode';
    button.setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to dark mode');
  }

  applyTheme(document.documentElement.dataset.theme || (systemTheme.matches ? 'dark' : 'light'));
  button.hidden = false;
  button.addEventListener('click', () => {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    manualTheme = true;
    applyTheme(next);
    try { localStorage.setItem(storageKey, next); } catch (error) {}
  });
  systemTheme.addEventListener('change', event => {
    if (!manualTheme) applyTheme(event.matches ? 'dark' : 'light');
  });
  window.addEventListener('storage', event => {
    if (event.key !== storageKey && event.key !== null) return;
    manualTheme = event.newValue === 'light' || event.newValue === 'dark';
    applyTheme(manualTheme ? event.newValue : (systemTheme.matches ? 'dark' : 'light'));
  });
})();
