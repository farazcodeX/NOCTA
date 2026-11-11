import { NavLink } from 'react-router-dom';
import type { LucideIcon } from 'lucide-react';

export function NavigationItem({
  to,
  label,
  icon: Icon,
  unavailable = false,
}: {
  to: string;
  label: string;
  icon: LucideIcon;
  unavailable?: boolean;
}) {
  const content = (
    <>
      <Icon aria-hidden="true" />
      <span>{label}</span>
    </>
  );
  return unavailable ? (
    <span
      className="nav-item nav-item--unavailable"
      aria-disabled="true"
      title={`${label} — coming soon`}
    >
      {content}
      <span className="sr-only"> — coming soon</span>
    </span>
  ) : (
    <NavLink
      to={to}
      end
      className={({ isActive }) => `nav-item ${isActive ? 'is-active' : ''}`}
    >
      {content}
    </NavLink>
  );
}
