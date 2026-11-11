import { Symbol } from './Symbol';
import { Action, IconAction } from './Action';
export function BlankState({ heading, children, error = false, onRetry }) {
  return (
    <div
      className={`blank-state ${error ? 'blank-error' : ''}`}
      role={error ? 'alert' : undefined}
    >
      <Symbol name={error ? 'alert' : 'music'} />
      <h3>{heading}</h3>
      <p>{children}</p>
      {onRetry && (
        <Action tone="subtle" onClick={onRetry}>
          Try again
        </Action>
      )}
    </div>
  );
}
export function Toast({ children, onClose }) {
  return (
    <div role="status" className="toast">
      <span>{children}</span>
      <IconAction symbol="close" label="Dismiss notice" onClick={onClose} />
    </div>
  );
}
export function Status({ children, state = 'draft' }) {
  return (
    <span className={`status status-${state}`}>
      <i aria-hidden="true" />
      {children ?? state}
    </span>
  );
}
export function Placeholder({ label = 'Loading', kind = 'line' }) {
  return (
    <div className={`placeholder placeholder-${kind}`} role="status">
      <span className="visually-hidden">{label}</span>
    </div>
  );
}
export function ContentSection({ heading, children, className = '' }) {
  return (
    <section className={`content-section ${className}`} aria-label={heading}>
      <h2>{heading}</h2>
      {children}
    </section>
  );
}
