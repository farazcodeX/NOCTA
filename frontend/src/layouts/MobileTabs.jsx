import { NavLink } from 'react-router-dom';
import { Symbol } from '../components/Symbol';
import { destinations } from './navigation';
import { useTabBarHeight } from '../hooks/useTabBarHeight';
export function MobileTabs({ presentation }) {
  const ref = useTabBarHeight();
  return (
    <nav
      ref={ref}
      className="mobile-tabs material"
      aria-label="Mobile navigation"
    >
      {destinations.map((item) =>
        item.url ? (
          <NavLink
            end
            key={item.text}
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
            <span>{item.text}</span>
            <span className="visually-hidden">Coming soon</span>
          </span>
        ),
      )}
    </nav>
  );
}
