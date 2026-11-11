import { useLayoutEffect, useRef } from 'react';
/** Keep enlarged navigation clear of the floating player without guessing text height. */
export function useTabBarHeight() {
  const element = useRef(null);
  useLayoutEffect(() => {
    if (!element.current || !globalThis.ResizeObserver) return;
    const bar = element.current;
    const observer = new ResizeObserver(() => {
      if (bar.clientHeight)
        bar
          .closest('.shell-frame')
          ?.style.setProperty(
            '--tab-height',
            `${bar.getBoundingClientRect().height}px`,
          );
    });
    observer.observe(bar);
    return () => observer.disconnect();
  }, []);
  return element;
}
