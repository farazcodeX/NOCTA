import { Outlet } from 'react-router-dom';
import { UserRound } from 'lucide-react';
import { Sidebar, MobileNavigation } from './Navigation';
import { PlayerDock, type DockSample } from './PlayerDock';
import { SearchInput } from '../shared/ui/Input';
import { IconButton } from '../shared/ui/Button';

export function AppShell({
  preview = false,
  sample,
  playlists,
}: {
  preview?: boolean;
  sample?: DockSample;
  playlists?: readonly string[];
}) {
  return (
    <div className={`app-shell ${preview ? 'app-shell--preview' : ''}`}>
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <Sidebar preview={preview} playlists={playlists} />
      <div className="main-region">
        <header className="desktop-header">
          <SearchInput disabled label="Search — coming soon" />
          <IconButton
            icon={UserRound}
            label="Account — coming soon"
            variant="secondary"
            disabled
          />
        </header>
        <main id="main-content" tabIndex={-1}>
          <Outlet />
        </main>
      </div>
      <PlayerDock sample={sample} />
      <MobileNavigation preview={preview} />
    </div>
  );
}
