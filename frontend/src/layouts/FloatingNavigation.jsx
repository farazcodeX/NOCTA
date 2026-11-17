import { useEffect, useRef, useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { Symbol } from '../components/Symbol';
import { Appearance } from '../components/Appearance';

export function FloatingNavigation({ signedIn }) {
  const [open, setOpen] = useState(false);
  const area = useRef(null);
  const trigger = useRef(null);
  useEffect(() => {
    if (!open) return;
    const dismiss = (event) => {
      if (!area.current?.contains(event.target)) setOpen(false);
    };
    document.addEventListener('pointerdown', dismiss);
    return () => document.removeEventListener('pointerdown', dismiss);
  }, [open]);
  return (
    <header
      className="floating-header"
      ref={area}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(event) => {
        if (event.key === 'Escape' && open) {
          setOpen(false);
          trigger.current?.focus();
        }
      }}
    >
      <nav className="floating-nav material" aria-label="Main navigation">
        <Link to="/" className="wordmark" aria-label="NOCTA home">
          NOCTA
        </Link>
        <div className="nav-destinations">
          {[
            ['/', 'home', 'Home'],
            ['/discover', 'discover', 'Discover'],
            ['/search', 'search', 'Search'],
            ['/library', 'queue', 'Library'],
          ].map(([url, symbol, label]) => (
            <NavLink key={url} to={url} end>
              <Symbol name={symbol} />
              <span>{label}</span>
            </NavLink>
          ))}
        </div>
        <Link
          className="nav-account"
          to={signedIn ? '/account' : '/auth/sign-in'}
          aria-label={signedIn ? 'Account' : 'Sign in'}
        >
          <Symbol name="person" />
          <span>{signedIn ? 'Account' : 'Sign in'}</span>
        </Link>
        <button
          className="nav-settings"
          type="button"
          ref={trigger}
          aria-label="Appearance and settings"
          aria-expanded={open}
          aria-controls="appearance-panel"
          onClick={() => setOpen(!open)}
        >
          <span aria-hidden="true">•••</span>
        </button>
      </nav>
      <section
        hidden={!open}
        id="appearance-panel"
        className="appearance-panel material"
        aria-label="Appearance settings"
      >
        <h2>Make yourself at home.</h2>
        <p>A little less distraction. More music.</p>
        <Appearance />
      </section>
    </header>
  );
}
