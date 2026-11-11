import { useId } from 'react';
import { Symbol } from './Symbol';
export function Field({ label, help, invalid, ...rest }) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        aria-describedby={help ? `${id}-help` : undefined}
        aria-invalid={!!invalid}
        {...rest}
      />
      {help && (
        <small id={`${id}-help`} className={invalid ? 'invalid' : ''}>
          {help}
        </small>
      )}
    </div>
  );
}
export function SearchField({
  disabled = false,
  label = 'Search music',
  ...rest
}) {
  const id = useId();
  return (
    <div className="search-field">
      <Symbol name="search" />
      <label className="visually-hidden" htmlFor={id}>
        {label}
      </label>
      <input
        id={id}
        type="search"
        disabled={disabled}
        placeholder="What do you want to play?"
        {...rest}
      />
    </div>
  );
}
