// Run before paint so saved and system appearances share the same first frame.
(() => {
  let mode = 'system';
  let opaque = false;
  try {
    const saved = localStorage.getItem('nocta-appearance');
    if (['light', 'dark', 'system'].includes(saved)) mode = saved;
    opaque = localStorage.getItem('nocta-opaque') === 'true';
  } catch {
    /* Storage may be unavailable in private or restricted contexts. */
  }
  document.documentElement.dataset.theme =
    mode === 'system'
      ? matchMedia('(prefers-color-scheme: dark)').matches
        ? 'dark'
        : 'light'
      : mode;
  document.documentElement.dataset.opaque = String(opaque);
})();
