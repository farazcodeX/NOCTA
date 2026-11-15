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
  const [resolved, setResolved] = useState(
    () => document.documentElement.dataset.theme ?? 'light',
  );
  const [opaque, setOpaque] = useState(
    () => preference('nocta-opaque', 'false') === 'true',
  );
  useEffect(() => {
    const media = window.matchMedia?.('(prefers-color-scheme: dark)');
    const apply = () => {
      const theme =
        mode === 'system' ? (media?.matches ? 'dark' : 'light') : mode;
      document.documentElement.dataset.theme = theme;
      setResolved(theme);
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
  const dark = resolved === 'dark';
  return (
    <div className="appearance-controls">
      <button
        type="button"
        className="glass-appearance-switch"
        aria-label="Light / Dark appearance"
        aria-describedby="appearance-switch-help"
        aria-pressed={dark}
        onClick={() => setMode(dark ? 'light' : 'dark')}
      >
        <span className="glass-switch-caption" aria-hidden="true">
          {dark ? 'Dark' : 'Light'}
        </span>
        <span className="glass-switch-lens" aria-hidden="true">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
          >
            {dark ? (
              <path
                d="M20 15.5A8.5 8.5 0 0 1 8.5 4a8.5 8.5 0 1 0 11.5 11.5Z"
                fill="currentColor"
                stroke="none"
              />
            ) : (
              <>
                <circle cx="12" cy="12" r="4" />
                <path d="M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2" />
              </>
            )}
          </svg>
        </span>
      </button>
      <span id="appearance-switch-help" className="visually-hidden">
        Dark when pressed; Light when not pressed.
      </span>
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
