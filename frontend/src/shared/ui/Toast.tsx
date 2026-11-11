import { X } from 'lucide-react';
import { IconButton } from './Button';
export function Toast({
  message,
  onDismiss,
  tone = 'info',
}: {
  message: string;
  onDismiss: () => void;
  tone?: 'info' | 'error';
}) {
  return (
    <div
      className={`toast toast--${tone}`}
      role={tone === 'error' ? 'alert' : 'status'}
    >
      <span>{message}</span>
      <IconButton
        icon={X}
        label="Dismiss notification"
        variant="ghost"
        onClick={onDismiss}
      />
    </div>
  );
}
