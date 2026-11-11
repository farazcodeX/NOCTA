import { useId } from 'react';
export function SegmentedControl({
  label,
  choices,
  selected,
  onSelect,
  children,
}) {
  const group = useId();
  function onKey(event, index) {
    const delta = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    const target =
      event.key === 'Home'
        ? 0
        : event.key === 'End'
          ? choices.length - 1
          : delta
            ? (index + delta + choices.length) % choices.length
            : null;
    if (target === null) return;
    event.preventDefault();
    onSelect(choices[target]);
    event.currentTarget.parentElement.children[target].focus();
  }
  return (
    <div className="segments">
      <div role="tablist" aria-label={label}>
        {choices.map((choice, index) => (
          <button
            type="button"
            role="tab"
            key={choice}
            id={`${group}-${index}`}
            aria-selected={choice === selected}
            aria-controls={`${group}-content`}
            tabIndex={choice === selected ? 0 : -1}
            onKeyDown={(event) => onKey(event, index)}
            onClick={() => onSelect(choice)}
          >
            {choice}
          </button>
        ))}
      </div>
      <div
        role="tabpanel"
        id={`${group}-content`}
        aria-labelledby={`${group}-${choices.indexOf(selected)}`}
        tabIndex={0}
      >
        {children}
      </div>
    </div>
  );
}
