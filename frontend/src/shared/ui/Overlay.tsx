import { useEffect, useId, useRef, type ReactNode } from 'react';
import { X } from 'lucide-react';
import { IconButton } from './Button';

type OverlayProps = {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  variant?: 'modal' | 'drawer' | 'sheet';
};
export function Modal({
  open,
  onClose,
  title,
  children,
  variant = 'modal',
}: OverlayProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const origin = useRef<HTMLElement | null>(null);
  const titleId = useId();
  const dragStart = useRef<number | null>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      origin.current = document.activeElement as HTMLElement;
      dialog.showModal();
    }
    if (!open && dialog.open) dialog.close();
    if (!open) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = previousOverflow;
      origin.current?.focus();
    };
  }, [open]);
  return (
    <dialog
      ref={ref}
      className={`overlay overlay--${variant} glass`}
      aria-labelledby={titleId}
      onKeyDown={(event) => {
        if (event.key !== 'Tab') return;
        const controls = Array.from(
          event.currentTarget.querySelectorAll<HTMLElement>(
            'button:not(:disabled), a[href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])',
          ),
        ).filter((node) => node.getClientRects().length > 0);
        const first = controls[0];
        const last = controls[controls.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last?.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first?.focus();
        }
      }}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClose={() => {
        if (open) onClose();
      }}
      onClick={(event) => {
        if (event.target !== event.currentTarget) return;
        const rect = event.currentTarget.getBoundingClientRect();
        if (
          event.clientX < rect.left ||
          event.clientX > rect.right ||
          event.clientY < rect.top ||
          event.clientY > rect.bottom
        )
          onClose();
      }}
    >
      {variant === 'sheet' && (
        <div
          className="sheet-grabber"
          onPointerDown={(event) => {
            dragStart.current = event.clientY;
            event.currentTarget.setPointerCapture(event.pointerId);
          }}
          onPointerUp={(event) => {
            if (
              dragStart.current !== null &&
              event.clientY - dragStart.current > 60
            )
              onClose();
            dragStart.current = null;
          }}
          aria-hidden="true"
        >
          <span />
        </div>
      )}
      <header className="overlay-header">
        <h2 id={titleId}>{title}</h2>
        <IconButton
          icon={X}
          label={`Close ${title}`}
          variant="ghost"
          onClick={onClose}
        />
      </header>
      <div className="overlay-content">{children}</div>
    </dialog>
  );
}
export function Drawer(props: Omit<OverlayProps, 'variant'>) {
  return <Modal {...props} variant="drawer" />;
}
export function BottomSheet(props: Omit<OverlayProps, 'variant'>) {
  return <Modal {...props} variant="sheet" />;
}
