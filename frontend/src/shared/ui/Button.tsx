import type { ComponentPropsWithRef } from 'react';
import type { LucideIcon } from 'lucide-react';

type ButtonProps = ComponentPropsWithRef<'button'> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
};
export function Button({
  variant = 'primary',
  className = '',
  type = 'button',
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`button button--${variant} ${className}`}
      {...props}
    />
  );
}
export function IconButton({
  icon: Icon,
  label,
  ...props
}: Omit<ButtonProps, 'children'> & { icon: LucideIcon; label: string }) {
  return (
    <Button
      {...props}
      aria-label={label}
      title={label}
      className={`icon-button ${props.className ?? ''}`}
    >
      <Icon aria-hidden="true" />
    </Button>
  );
}
