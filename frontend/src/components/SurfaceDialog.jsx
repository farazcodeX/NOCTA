import { useId, useLayoutEffect, useRef } from 'react';
import { IconAction } from './Action';
export function SurfaceDialog({
  visible,
  dismiss,
  heading,
  placement = 'center',
  children,
}) {
  const node = useRef(null);
  const headingId = useId();
  const start = useRef(null);
  useLayoutEffect(() => {
    const dialog = node.current;
    if (!visible) return;
    const returnTo = document.activeElement;
    const scrolling = document.body.style.overflow;
    dialog.showModal();
    document.body.style.overflow = 'hidden';
    return () => {
      dialog.close();
      document.body.style.overflow = scrolling;
      returnTo?.focus();
    };
  }, [visible]);
  function wrapFocus(event) {
    if (event.key !== 'Tab') return;
    const controls = [
      ...node.current.querySelectorAll(
        'button:not(:disabled),input:not(:disabled),a[href],select:not(:disabled),textarea:not(:disabled),[tabindex="0"]',
      ),
    ].filter((element) => element.getClientRects().length);
    const target =
      event.shiftKey && document.activeElement === controls[0]
        ? controls.at(-1)
        : !event.shiftKey && document.activeElement === controls.at(-1)
          ? controls[0]
          : null;
    if (target) {
      event.preventDefault();
      target.focus();
    }
  }
  return (
    <dialog
      ref={node}
      className={`surface-dialog surface-${placement} material`}
      aria-labelledby={headingId}
      onKeyDown={wrapFocus}
      onCancel={(event) => {
        event.preventDefault();
        dismiss();
      }}
      onClick={(event) => {
        if (event.target !== node.current) return;
        const bounds = node.current.getBoundingClientRect();
        if (
          event.clientX < bounds.left ||
          event.clientX > bounds.right ||
          event.clientY < bounds.top ||
          event.clientY > bounds.bottom
        )
          dismiss();
      }}
    >
      {placement === 'bottom' && (
        <div
          className="sheet-handle"
          aria-hidden="true"
          onPointerDown={(event) => {
            start.current = event.clientY;
            event.currentTarget.setPointerCapture(event.pointerId);
          }}
          onPointerUp={(event) => {
            if (start.current !== null && event.clientY - start.current > 64)
              dismiss();
            start.current = null;
          }}
        >
          <span />
        </div>
      )}
      <div className="dialog-heading">
        <h2 id={headingId}>{heading}</h2>
        <IconAction
          symbol="close"
          label={`Close ${heading}`}
          onClick={dismiss}
        />
      </div>
      {children}
    </dialog>
  );
}
