import { AlertCircle, Music2 } from 'lucide-react';
import type { ReactNode } from 'react';
import { Button } from './Button';

export function StatusIndicator({
  status,
  children,
}: {
  status: 'uploading' | 'processing' | 'ready' | 'failed' | 'draft' | 'warning';
  children?: ReactNode;
}) {
  return (
    <span className={`status status--${status}`}>
      <span aria-hidden="true" />
      {children ?? status[0].toUpperCase() + status.slice(1)}
    </span>
  );
}
export function Skeleton({
  label = 'Loading',
  variant = 'line',
}: {
  label?: string;
  variant?: 'line' | 'artwork' | 'row';
}) {
  return (
    <div role="status" className={`skeleton skeleton--${variant}`}>
      <span className="sr-only">{label}</span>
    </div>
  );
}
export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <Music2 aria-hidden="true" />
      <h3>{title}</h3>
      <p>{description}</p>
      {action}
    </div>
  );
}
export function ErrorState({
  title = 'Something went wrong',
  description = 'Please try again.',
  onRetry,
}: {
  title?: string;
  description?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="error-state" role="alert">
      <AlertCircle aria-hidden="true" />
      <h3>{title}</h3>
      <p>{description}</p>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}
