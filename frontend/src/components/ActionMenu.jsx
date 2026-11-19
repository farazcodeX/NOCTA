import { useEffect, useRef, useState } from 'react';
import { Action } from './Action';
import { Symbol } from './Symbol';
export function ActionMenu({ label, ariaLabel, options }) {
  const [expanded, expand] = useState(false);
  const area = useRef(null);
  const trigger = useRef(null);
  const close = () => {
    expand(false);
    trigger.current?.focus();
  };
  useEffect(() => {
    if (!expanded) return;
    area.current.querySelector('[role="menuitem"]')?.focus();
    const dismiss = (event) => {
      if (!area.current?.contains(event.target)) expand(false);
    };
    document.addEventListener('pointerdown', dismiss);
    return () => document.removeEventListener('pointerdown', dismiss);
  }, [expanded]);
  return (
    <div
      className="action-menu"
      ref={area}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) expand(false);
      }}
      onKeyDown={(event) => {
        if (event.key === 'Escape') close();
        if (
          !expanded ||
          !['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)
        )
          return;
        event.preventDefault();
        const entries = [...area.current.querySelectorAll('[role="menuitem"]')];
        let index = entries.indexOf(document.activeElement);
        index =
          event.key === 'Home'
            ? 0
            : event.key === 'End'
              ? entries.length - 1
              : (index +
                  (event.key === 'ArrowDown' ? 1 : -1) +
                  entries.length) %
                entries.length;
        entries[index]?.focus();
      }}
    >
      <Action
        tone="subtle"
        ref={trigger}
        aria-label={ariaLabel}
        aria-haspopup="menu"
        aria-expanded={expanded}
        onClick={() => expand(!expanded)}
        onKeyDown={(event) => {
          if (!expanded && event.key === 'ArrowDown') {
            event.preventDefault();
            expand(true);
          }
        }}
      >
        {label}
        <Symbol name="down" />
      </Action>
      {expanded && (
        <div className="material" role="menu" aria-label={ariaLabel || label}>
          {options.map((option) => (
            <button
              key={option.label}
              type="button"
              role="menuitem"
              onClick={() => {
                close();
                option.run();
              }}
            >
              {option.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
