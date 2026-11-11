import createClient from 'openapi-fetch';
import type { paths } from './generated/schema';
import type { SessionStore } from '../auth/session';
import { sessionStore } from '../auth/session';
import { getApiOrigin } from './config';
import { errorFromResponse } from './errors';

export function createApiClient(
  origin: string,
  session: SessionStore = sessionStore,
  fetcher: typeof fetch = fetch,
) {
  const client = createClient<paths>({
    baseUrl: origin,
    credentials: 'omit',
    fetch: fetcher,
  });
  client.use({
    onRequest({ request }) {
      const url = new URL(request.url);
      if (url.origin !== origin || !url.pathname.startsWith('/api/v1/'))
        throw new Error('Refusing a request outside the trusted API.');
      // Never attach access credentials to public media-ticket URLs.
      if (url.searchParams.has('ticket'))
        throw new Error('Use the browser media contract for playback tickets.');
      const tokens = session.getSnapshot();
      if (tokens)
        request.headers.set('Authorization', `Bearer ${tokens.access}`);
      request.headers.set('Accept', 'application/json');
      return request;
    },
    async onResponse({ response }) {
      if (!response.ok) throw await errorFromResponse(response);
      return response;
    },
  });
  return client;
}
// Lazy configuration: this milestone makes no API requests during shell render.
let client: ReturnType<typeof createApiClient> | undefined;
export function getApiClient() {
  return (client ??= createApiClient(getApiOrigin()));
}
