/** Memory-only, tab-scoped credential boundary; refresh orchestration is a later feature. */
export function makeSession() {
  const subscribers = new Set();
  let current = null;
  const publish = () => subscribers.forEach((listener) => listener());
  return {
    read: () => current,
    listen(listener) {
      subscribers.add(listener);
      return () => subscribers.delete(listener);
    },
    set(pair) {
      if (
        typeof pair?.access !== 'string' ||
        typeof pair?.refresh !== 'string' ||
        !pair.access ||
        !pair.refresh
      )
        throw new Error('A complete token pair is required.');
      current = Object.freeze({ access: pair.access, refresh: pair.refresh });
      publish();
    },
    forget() {
      current = null;
      publish();
    },
  };
}
export const session = makeSession();
