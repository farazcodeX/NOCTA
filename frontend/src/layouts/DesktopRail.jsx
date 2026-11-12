import { Link, NavLink } from 'react-router-dom';
import { Symbol } from '../components/Symbol';
import { destinations } from './navigation';
export function DesktopRail({ presentation }) {
  return (
    <aside className="desktop-rail">
      <Link to="/" className="wordmark" aria-label="NOCTA home">
        NOCTA
      </Link>
      <nav aria-label="Desktop navigation">
        {destinations
          .filter(({ text }) =>
            ['Home', 'Discover', 'Search', 'Library'].includes(text),
          )
          .map((item) =>
            item.url ? (
              <NavLink
                key={item.text}
                end
                to={presentation ? '/design-review' : item.url}
              >
                <Symbol name={item.symbol} />
                <span>{item.text}</span>
              </NavLink>
            ) : (
              <span
                key={item.text}
                className="unavailable"
                aria-disabled="true"
                title={`${item.text} — coming soon`}
              >
                <Symbol name={item.symbol} />
                <span>
                  {item.text === 'Library' ? 'Your Library' : item.text}
                </span>
                <small className="availability">Soon</small>
              </span>
            ),
          )}
      </nav>
      <section className="rail-playlists" aria-label="Playlists">
        <h2>PLAYLISTS</h2>
        {presentation ? (
          <ul>
            {presentation.railTitles.map((title) => (
              <li key={title}>{title}</li>
            ))}
          </ul>
        ) : (
          <p>Your playlists will appear here.</p>
        )}
      </section>
    </aside>
  );
}
