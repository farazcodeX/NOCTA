import '../styles/listening.css';
import { usePlayer } from '../features/playback/Player';
import { Outlet, useLocation, useNavigation } from 'react-router-dom';
import { FloatingNavigation } from './FloatingNavigation';
import { TransportBar } from './TransportBar';
import { useSyncExternalStore } from 'react';
import { session } from '../authentication/session';
export function ShellFrame({ presentation, children }) {
  const player = usePlayer();
  const { pathname } = useLocation();
  const { state } = useNavigation();
  const isTrack = pathname.startsWith('/track/');
  const pair = useSyncExternalStore(session.listen, session.read, () => null);
  return (
    <div className={`shell-frame ${isTrack ? 'track-shell' : ''}`}>
      <a className="skip" href="#content">
        Skip to content
      </a>
      <FloatingNavigation key={pathname} signedIn={Boolean(pair)} />
      <div className="workspace">
        <span role="status" className="visually-hidden">
          {state === 'loading' ? 'Loading page' : ''}
        </span>
        <main id="content" tabIndex={-1} aria-busy={state === 'loading'}>
          {children ?? <Outlet />}
        </main>
      </div>
      {(!isTrack || player?.track) && (
        <TransportBar sample={presentation?.player} />
      )}
    </div>
  );
}
