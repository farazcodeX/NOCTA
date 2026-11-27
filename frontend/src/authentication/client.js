import { sendRequest } from '../services/send';
import { makeApi } from '../services/api';
import { apiOrigin } from '../services/origin';
import { session } from './session';

export function makeAuthClient({
  origin,
  credentials = session,
  send = sendRequest,
}) {
  const anonymous = makeApi({
    origin,
    send,
    credentials: { read: () => null },
  });
  const authorized = makeApi({ origin, send, credentials });
  let rotation;
  async function refresh(pair) {
    if (!rotation || rotation.pair !== pair) {
      const task = anonymous('auth_refresh_create', {
        payload: { refresh: pair.refresh },
      })
        .then((next) => {
          if (credentials.read() !== pair) throw new Error('Session changed.');
          credentials.set(next);
          return credentials.read();
        })
        .catch((error) => {
          if (credentials.read() === pair) credentials.forget();
          throw error;
        });
      rotation = { pair, task };
    }
    return rotation.task;
  }
  return {
    anonymous,
    async request(operation, options) {
      const pair = credentials.read();
      const scope = credentials.scope?.();
      try {
        return await authorized(operation, options);
      } catch (error) {
        if (error.status !== 401 || !pair || credentials.scope?.() !== scope)
          throw error;
        if (credentials.read() === pair) await refresh(pair);
        if (!credentials.read() || credentials.scope?.() !== scope) throw error;
        const retryPair = credentials.read();
        try {
          return await authorized(operation, options);
        } catch (retryError) {
          if (retryError.status === 401 && credentials.read() === retryPair)
            credentials.forget();
          throw retryError;
        }
      }
    },
    async login(payload) {
      const previous = credentials.read();
      const revision = credentials.version();
      const pair = await anonymous('auth_login_create', { payload });
      if (credentials.read() !== previous || credentials.version() !== revision)
        throw new Error('Session changed. Please sign in again.');
      credentials.forget();
      credentials.set(pair);
    },
    async logout() {
      const pair = credentials.read();
      // Revoke with the captured access token; local access ends immediately.
      const revoke = makeApi({
        origin,
        send,
        credentials: { read: () => pair },
      });
      credentials.forget();
      if (pair) await revoke('auth_logout_current_create');
    },
  };
}
let instance;
export function authClient() {
  return (instance ??= makeAuthClient({
    origin: apiOrigin(import.meta.env.VITE_API_ORIGIN, window.location.origin),
  }));
}
export function safeDestination(value) {
  if (
    typeof value !== 'string' ||
    !value.startsWith('/') ||
    value.startsWith('//') ||
    value.includes('\\') ||
    [...value].some((character) => character.charCodeAt(0) <= 32)
  )
    return '/account';
  const url = new URL(value, 'https://nocta.invalid');
  if (
    url.origin !== 'https://nocta.invalid' ||
    url.pathname.startsWith('/auth/')
  )
    return '/account';
  return url.pathname + url.search + url.hash;
}

export function signInPath({ pathname, search, hash }) {
  return `/auth/sign-in?returnTo=${encodeURIComponent(pathname + search + hash)}`;
}
