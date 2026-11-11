/** Tokens live in this tab's memory only. No storage, cookies, URLs or refresh loop. */
export type SessionTokens = Readonly<{ access: string; refresh: string }>;
export function createSessionStore() {
  let tokens: SessionTokens | null = null;
  const listeners = new Set<() => void>();
  return {
    getSnapshot: () => tokens,
    subscribe: (listener: () => void) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    replace: (next: SessionTokens) => {
      tokens = Object.freeze({ ...next });
      listeners.forEach((listener) => listener());
    },
    clear: () => {
      tokens = null;
      listeners.forEach((listener) => listener());
    },
  };
}
export type SessionStore = ReturnType<typeof createSessionStore>;
export const sessionStore = createSessionStore();
