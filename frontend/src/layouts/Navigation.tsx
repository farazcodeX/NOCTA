import { useEffect, useRef } from 'react';
import { Compass, Home, Library, Search, UserRound } from 'lucide-react';
import { Link } from 'react-router-dom';
import { NavigationItem } from '../shared/ui/NavigationItem';

const items = [
  { label: 'Home', icon: Home, to: '/', unavailable: false },
  { label: 'Discover', icon: Compass, to: '/discover', unavailable: true },
  { label: 'Search', icon: Search, to: '/search', unavailable: true },
  { label: 'Library', icon: Library, to: '/library', unavailable: true },
  { label: 'Profile', icon: UserRound, to: '/profile', unavailable: true },
];
export function Sidebar({
  preview = false,
  playlists,
}: {
  preview?: boolean;
  playlists?: readonly string[];
}) {
  return (
    <aside className="sidebar">
      <Link className="brand" to="/" aria-label="NOCTA home">
        NOCTA
      </Link>
      <nav aria-label="Primary">
        {items
          .filter((item) => !['Discover', 'Profile'].includes(item.label))
          .map((item) => (
            <NavigationItem
              key={item.label}
              {...item}
              to={
                preview && item.label === 'Home' ? '/design-preview' : item.to
              }
              label={item.label === 'Library' ? 'Your Library' : item.label}
            />
          ))}
      </nav>
      <div className="sidebar-playlists">
        <h2>PLAYLISTS</h2>
        {preview ? (
          <ul>
            {playlists?.map((title) => (
              <li key={title}>{title}</li>
            ))}
          </ul>
        ) : (
          <p>Your playlists will appear here.</p>
        )}
      </div>
    </aside>
  );
}
export function MobileNavigation({ preview = false }: { preview?: boolean }) {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => {
    const node = ref.current;
    if (!node || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(() => {
      const height = node.getBoundingClientRect().height;
      if (height > 0)
        node.parentElement?.style.setProperty(
          '--mobile-nav-height',
          `${height}px`,
        );
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);
  return (
    <nav
      ref={ref}
      className="mobile-navigation glass"
      aria-label="Mobile primary"
    >
      {items.map((item) => (
        <NavigationItem
          key={item.label}
          {...item}
          to={preview && item.label === 'Home' ? '/design-preview' : item.to}
        />
      ))}
    </nav>
  );
}
