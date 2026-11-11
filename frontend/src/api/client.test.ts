import { describe, expect, it, vi } from 'vitest';
import { createApiClient } from './client';
import { createSessionStore } from '../auth/session';
import { validateApiOrigin } from './config';
import { ApiError, parseRetryAfter } from './errors';
import { trustedPaginationUrl } from './pagination';
import { makeQueryClient } from '../app/query-client';
const origin = 'https://api.nocta.example';
describe('API boundaries', () => {
  it('validates origins, secure transport and local development exceptions', () => {
    expect(validateApiOrigin('', origin)).toBe(origin);
    expect(validateApiOrigin('http://127.0.0.1:8000', origin, true)).toBe(
      'http://127.0.0.1:8000',
    );
    for (const value of [
      'http://api.example',
      'https://user:pass@api.example',
      'https://api.example/api/v1/',
      'https://api.example?key=secret',
      'https://api.example/#fragment',
    ])
      expect(() => validateApiOrigin(value, origin)).toThrow();
  });
  it('attaches in-memory credentials and omits cookies', async () => {
    const store = createSessionStore();
    store.replace({ access: 'sample-access', refresh: 'sample-refresh' });
    const fetcher = vi
      .fn<typeof fetch>()
      .mockImplementation(async () =>
        Response.json({ count: 0, results: [], next: null, previous: null }),
      );
    const client = createApiClient(origin, store, fetcher);
    await client.GET('/api/v1/tracks/');
    const request = fetcher.mock.calls[0][0] as Request;
    expect(request.headers.get('Authorization')).toBe('Bearer sample-access');
    expect(request.credentials).toBe('omit');
    store.clear();
    await client.GET('/api/v1/tracks/');
    expect(
      (fetcher.mock.calls[1][0] as Request).headers.has('Authorization'),
    ).toBe(false);
  });
  it('keeps cancellation effective at the fetch boundary', async () => {
    const controller = new AbortController();
    const fetcher = vi.fn<typeof fetch>().mockImplementation(async (input) => {
      const request = input as Request;
      controller.abort();
      request.signal.throwIfAborted();
      return Response.json({});
    });
    await expect(
      createApiClient(origin, createSessionStore(), fetcher).GET(
        '/api/v1/tracks/',
        { signal: controller.signal },
      ),
    ).rejects.toMatchObject({ name: 'AbortError' });
  });
  it('preserves backend error codes, field details, retry hints and request IDs', async () => {
    const fetcher = vi.fn<typeof fetch>().mockResolvedValue(
      Response.json(
        {
          error: {
            code: 'invalid',
            message: 'Request failed',
            details: { title: ['Required'] },
          },
        },
        {
          status: 400,
          headers: { 'X-Request-ID': 'request-1', 'Retry-After': '30' },
        },
      ),
    );
    await expect(
      createApiClient(origin, createSessionStore(), fetcher).GET(
        '/api/v1/tracks/',
      ),
    ).rejects.toMatchObject({
      status: 400,
      code: 'invalid',
      requestId: 'request-1',
      retryAfterSeconds: 30,
      details: { title: ['Required'] },
    });
  });
  it('does not render a proxy HTML body as an error message', async () => {
    const fetcher = vi.fn<typeof fetch>().mockResolvedValue(
      new Response('<script>private upstream detail</script>', {
        status: 502,
        headers: { 'Content-Type': 'text/html' },
      }),
    );
    await expect(
      createApiClient(origin, createSessionStore(), fetcher).GET(
        '/api/v1/tracks/',
      ),
    ).rejects.toMatchObject({
      code: 'request_failed',
      message: 'Unable to complete this request. Please try again.',
    });
  });
  it('handles empty 204 responses', async () => {
    const fetcher = vi
      .fn<typeof fetch>()
      .mockResolvedValue(new Response(null, { status: 204 }));
    const result = await createApiClient(
      origin,
      createSessionStore(),
      fetcher,
    ).POST('/api/v1/auth/logout-current/');
    expect(result.data).toBeUndefined();
  });
  it('refuses to send bearer tokens outside the configured origin', async () => {
    const fetcher = vi.fn<typeof fetch>();
    await expect(
      createApiClient(origin, createSessionStore(), fetcher).GET(
        '/api/v1/tracks/',
        { baseUrl: 'https://untrusted.example' },
      ),
    ).rejects.toThrow('trusted API');
    expect(fetcher).not.toHaveBeenCalled();
  });
  it('validates pagination origins while preserving opaque cursors', () => {
    const next = '/api/v1/feed/?pagination=cursor&cursor=a%2Fb%3D';
    expect(trustedPaginationUrl(next, origin)).toBe(origin + next);
    expect(trustedPaginationUrl(null, origin)).toBeNull();
    for (const url of [
      'https://untrusted.example/api/v1/feed/',
      '//untrusted.example/api/v1/tracks/',
      '/admin/',
      'https://user:pass@api.nocta.example/api/v1/tracks/',
    ])
      expect(() => trustedPaginationUrl(url, origin)).toThrow();
  });
  it('parses numeric and HTTP-date retry delays', () => {
    expect(parseRetryAfter('30')).toBe(30);
    expect(parseRetryAfter('Thu, 01 Jan 1970 00:01:00 GMT', 0)).toBe(60);
    expect(parseRetryAfter('invalid')).toBeNull();
  });
  it('never retries unauthorized, rate-limited or mutation requests', () => {
    const client = makeQueryClient();
    const retry = client.getDefaultOptions().queries?.retry;
    expect(typeof retry).toBe('function');
    if (typeof retry !== 'function') throw new Error('Missing retry policy');
    for (const status of [401, 403, 429])
      expect(
        retry(0, new ApiError(status, 'denied', 'Denied', null, null, null)),
      ).toBe(false);
    expect(
      retry(
        0,
        new ApiError(503, 'unavailable', 'Unavailable', null, null, 120),
      ),
    ).toBe(false);
    expect(
      retry(
        0,
        new ApiError(503, 'unavailable', 'Unavailable', null, null, null),
      ),
    ).toBe(true);
    expect(
      retry(
        1,
        new ApiError(503, 'unavailable', 'Unavailable', null, null, null),
      ),
    ).toBe(false);
    expect(client.getDefaultOptions().mutations?.retry).toBe(false);
    client.clear();
  });
});
