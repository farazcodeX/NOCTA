import { Link, Outlet, useLocation } from 'react-router-dom';
import { DesktopRail } from './DesktopRail';
import { MobileTabs } from './MobileTabs';
import { TransportBar } from './TransportBar';
import { CatalogSearchEntry } from '../features/discovery/SearchEntry';
import { useSyncExternalStore } from 'react';
import { session } from '../authentication/session';
export function ShellFrame({ presentation, children }) {
  const { pathname } = useLocation();
  const isTrack = pathname.startsWith('/track/');
  const pair = useSyncExternalStore(session.listen, session.read, () => null);
  return (
    <div className={`shell-frame ${isTrack ? 'track-shell' : ''}`}>
      <a className="skip" href="#content">
        Skip to content
      </a>
      <DesktopRail presentation={presentation} />
      <div className="workspace">
        <header className="headbar">
          <CatalogSearchEntry presentation={presentation} />
          <Link className="action" to={pair ? '/account' : '/auth/sign-in'}>
            {pair ? 'Account' : 'Sign in'}
          </Link>
        </header>
        <main id="content" tabIndex={-1}>
          {children ?? <Outlet />}
        </main>
      </div>
      {!isTrack && <TransportBar sample={presentation?.player} />}
      <MobileTabs presentation={presentation} />
    </div>
  );
}
