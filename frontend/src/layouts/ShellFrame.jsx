import { Outlet } from 'react-router-dom';
import { DesktopRail } from './DesktopRail';
import { MobileTabs } from './MobileTabs';
import { TransportBar } from './TransportBar';
import { SearchField } from '../components/Fields';
import { IconAction } from '../components/Action';
export function ShellFrame({ presentation, children }) {
  return (
    <div className="shell-frame">
      <a className="skip" href="#content">
        Skip to content
      </a>
      <DesktopRail presentation={presentation} />
      <div className="workspace">
        <header className="headbar">
          <SearchField disabled label="Search — coming soon" />
          <IconAction symbol="person" label="Account — coming soon" disabled />
        </header>
        <main id="content" tabIndex={-1}>
          {children ?? <Outlet />}
        </main>
      </div>
      <TransportBar sample={presentation?.player} />
      <MobileTabs presentation={presentation} />
    </div>
  );
}
