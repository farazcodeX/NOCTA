/** Memory-only, tab-scoped credential boundary; client.js coordinates refresh rotation. */
export function makeSession() {
  const subscribers = new Set();
  let current = null;
  let revision = 0;
  let scope = 0;
  const publish = () => subscribers.forEach((listener) => listener());
  return {
    read: () => current,
    version: () => revision,
    scope: () => scope,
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
      if (!current) scope++;
      current = Object.freeze({ access: pair.access, refresh: pair.refresh });
      revision++;
      publish();
    },
    forget() {
      current = null;
      scope++;
      revision++;
      publish();
    },
  };
}
export const session = makeSession();
