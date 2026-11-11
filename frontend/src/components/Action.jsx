import { Symbol } from './Symbol';
export function Action({
  children,
  tone = 'accent',
  className = '',
  type = 'button',
  ...rest
}) {
  return (
    <button
      type={type}
      className={`action action-${tone} ${className}`}
      {...rest}
    >
      {children}
    </button>
  );
}
export function IconAction({ symbol, label, tone = 'subtle', ...rest }) {
  return (
    <Action
      tone={tone}
      className="icon-action"
      aria-label={label}
      title={label}
      {...rest}
    >
      <Symbol name={symbol} />
    </Action>
  );
}
