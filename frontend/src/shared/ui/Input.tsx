import { useId, type InputHTMLAttributes } from 'react';
import { Search } from 'lucide-react';

type InputProps = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  error?: string;
  hint?: string;
};
export function Input({
  label,
  error,
  hint,
  id: suppliedId,
  ...props
}: InputProps) {
  const generated = useId();
  const id = suppliedId ?? generated;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        {...props}
        id={id}
        className="input"
        aria-invalid={!!error}
        aria-describedby={error || hint ? `${id}-message` : undefined}
      />
      {(error || hint) && (
        <p
          id={`${id}-message`}
          className={error ? 'field-error' : 'text-secondary'}
        >
          {error || hint}
        </p>
      )}
    </div>
  );
}
export function SearchInput({
  label = 'Search music',
  ...props
}: Omit<InputProps, 'label'> & { label?: string }) {
  const id = useId();
  return (
    <div className="search-input">
      <Search aria-hidden="true" />
      <label htmlFor={id} className="sr-only">
        {label}
      </label>
      <input
        {...props}
        id={id}
        type="search"
        placeholder={props.placeholder ?? 'What do you want to play?'}
      />
    </div>
  );
}
