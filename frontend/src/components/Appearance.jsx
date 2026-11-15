import { useEffect, useState } from 'react';

function preference(key, fallback) {
  try {
    return localStorage.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
}
export function Appearance() {
  const [mode, setMode] = useState(() => {
    const value = preference('nocta-appearance', 'system');
    return ['light', 'dark', 'system'].includes(value) ? value : 'system';
  });
  const [opaque, setOpaque] = useState(
    () => preference('nocta-opaque', 'false') === 'true',
  );
  useEffect(() => {
    const media = window.matchMedia?.('(prefers-color-scheme: dark)');
    const apply = () => {
      const theme =
        mode === 'system' ? (media?.matches ? 'dark' : 'light') : mode;
      document.documentElement.dataset.theme = theme;
      document
        .querySelector('meta[name="theme-color"]')
        ?.setAttribute('content', theme === 'dark' ? '#08090a' : '#f3f2ee');
    };
    apply();
    media?.addEventListener('change', apply);
    try {
      localStorage.setItem('nocta-appearance', mode);
    } catch {
      /* Optional preference storage. */
    }
    return () => media?.removeEventListener('change', apply);
  }, [mode]);
  useEffect(() => {
    document.documentElement.dataset.opaque = String(opaque);
    try {
      localStorage.setItem('nocta-opaque', String(opaque));
    } catch {
      /* Optional preference storage. */
    }
  }, [opaque]);
  return (
    <div className="appearance-controls">
      <label htmlFor="appearance-mode">Appearance</label>
      <div className="appearance-select">
        <select
          id="appearance-mode"
          value={mode}
          onChange={(event) => setMode(event.target.value)}
        >
          <option value="system">System</option>
          <option value="light">Light</option>
          <option value="dark">Dark</option>
        </select>
      </div>
      <label className="transparency-option">
        <input
          type="checkbox"
          checked={opaque}
          onChange={(event) => setOpaque(event.target.checked)}
        />
        Reduce transparency
      </label>
    </div>
  );
}
