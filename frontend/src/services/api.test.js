import { describe, expect, it, vi } from 'vitest';
import { makeApi } from './api';
import { apiOrigin } from './origin';
import { makeSession } from '../authentication/session';
import { nextPageUrl } from '../utils/pagination';
import { createQueryCache } from '../application/query';
import { RequestFailure } from './failure';
const origin = 'https://api.nocta.example';

describe('plain JavaScript API infrastructure', () => {
  it('accepts trusted HTTPS origins and only loopback HTTP development', () => {
    expect(apiOrigin('', origin)).toBe(origin);
    expect(apiOrigin('http://127.0.0.1:8000', 'http://localhost:5173')).toBe(
      'http://127.0.0.1:8000',
    );
    for (const invalid of [
      'http://public.example',
      'https://api.example/api/v1/',
      'https://u:p@api.example',
      'https://api.example?key=x',
      'https://api.example/#x',
    ])
      expect(() => apiOrigin(invalid, origin)).toThrow();
    expect(() =>
      apiOrigin('http://127.0.0.1:8000', 'https://public.example'),
    ).toThrow();
  });
  it('uses the actual schema operation and memory-only bearer credentials', async () => {
    const credentials = makeSession();
    credentials.set({ access: 'sample', refresh: 'sample-rotation' });
    const send = vi.fn(async () =>
      Response.json({ count: 0, results: [], next: null, previous: null }),
    );
    const request = makeApi({ origin, credentials, send });
    await request('tracks_list', { query: { page: 2 } });
    expect(send.mock.calls[0][0].href).toBe(`${origin}/api/v1/tracks/?page=2`);
    expect(send.mock.calls[0][1].headers.get('Authorization')).toBe(
      'Bearer sample',
    );
    expect(send.mock.calls[0][1].credentials).toBe('omit');
    credentials.forget();
    await request('tracks_list');
    expect(send.mock.calls[1][1].headers.has('Authorization')).toBe(false);
    expect(() => credentials.set({ access: 'incomplete' })).toThrow();
  });
  it('rejects invented operations, unknown query keys and incomplete paths before fetch', async () => {
    const send = vi.fn();
    const api = makeApi({ origin, send });
    await expect(api('invented_endpoint')).rejects.toThrow(
      'Unknown backend operation',
    );
    await expect(
      api('tracks_list', { query: { imaginary: 'x' } }),
    ).rejects.toThrow('Unknown query');
    await expect(api('tracks_retrieve')).rejects.toThrow('Missing path');
    await expect(
      api('tracks_retrieve', { parameters: { id: '..' } }),
    ).rejects.toThrow('Invalid path');
    expect(send).not.toHaveBeenCalled();
  });
  it('encodes identifiers and request bodies using the backend method', async () => {
    const send = vi.fn(async () => Response.json({ title: 'Renamed' }));
    const api = makeApi({ origin, send });
    await api('tracks_partial_update', {
      parameters: { id: 'id/with?delimiters' },
      payload: { title: 'Renamed' },
      idempotencyKey: 'attempt-1',
    });
    expect(send.mock.calls[0][0].pathname).toContain('id%2Fwith%3Fdelimiters');
    expect(send.mock.calls[0][1]).toMatchObject({
      method: 'PATCH',
      body: '{"title":"Renamed"}',
    });
    expect(send.mock.calls[0][1].headers.get('Idempotency-Key')).toBe(
      'attempt-1',
    );
  });
  it('forwards AbortSignal and preserves cancellation', async () => {
    const abort = new AbortController();
    const send = vi.fn(async (_url, options) => {
      abort.abort();
      options.signal.throwIfAborted();
    });
    await expect(
      makeApi({ origin, send })('tracks_list', { signal: abort.signal }),
    ).rejects.toMatchObject({ name: 'AbortError' });
  });
  it('retains error codes, validation details, request IDs and retry delays', async () => {
    const send = vi.fn(async () =>
      Response.json(
        {
          error: {
            code: 'invalid',
            message: 'Request failed',
            details: { title: ['Required'] },
          },
        },
        {
          status: 429,
          headers: { 'X-Request-ID': 'req-2', 'Retry-After': '12' },
        },
      ),
    );
    await expect(
      makeApi({ origin, send })('tracks_list'),
    ).rejects.toMatchObject({
      status: 429,
      code: 'invalid',
      requestId: 'req-2',
      waitSeconds: 12,
      details: { title: ['Required'] },
    });
  });
  it('does not expose a proxy HTML body and accepts empty 204 replies', async () => {
    const send = vi
      .fn()
      .mockResolvedValueOnce(
        new Response('<b>private proxy detail</b>', { status: 502 }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    const api = makeApi({ origin, send });
    await expect(api('tracks_list')).rejects.toMatchObject({
      code: 'request_failed',
      message: 'This request could not be completed. Please try again.',
    });
    expect(await api('auth_logout_current_create')).toBeUndefined();
  });
  it('preserves cursors without forwarding pagination to another origin', () => {
    const cursor = '/api/v1/feed/?pagination=cursor&cursor=opaque%2Fvalue%3D';
    expect(nextPageUrl(cursor, origin)).toBe(origin + cursor);
    expect(nextPageUrl(null, origin)).toBeNull();
    for (const next of [
      'https://evil.example/api/v1/tracks/',
      '/admin/',
      '//evil.example/api/v1/feed/',
      'https://u:p@api.nocta.example/api/v1/tracks/',
    ])
      expect(() => nextPageUrl(next, origin)).toThrow();
  });
  it('has bounded transient query retries without early Retry-After or mutation retries', () => {
    const cache = createQueryCache();
    const retry = cache.getDefaultOptions().queries.retry;
    for (const status of [400, 401, 403, 409, 429])
      expect(retry(0, new RequestFailure({ status, waitSeconds: null }))).toBe(
        false,
      );
    expect(
      retry(0, new RequestFailure({ status: 503, waitSeconds: null })),
    ).toBe(true);
    expect(
      retry(1, new RequestFailure({ status: 503, waitSeconds: null })),
    ).toBe(false);
    expect(retry(0, new RequestFailure({ status: 503, waitSeconds: 60 }))).toBe(
      false,
    );
    expect(cache.getDefaultOptions().mutations.retry).toBe(false);
    cache.clear();
  });
});

it('accepts Browse pagination from the generated contract while retaining strict query validation', async () => {
  const send = vi.fn(async () =>
    Response.json({ count: 0, next: null, previous: null, results: [] }),
  );
  const api = makeApi({ origin, send });
  await api('discovery_tracks_retrieve', {
    query: { page: 2, page_size: 12, genre: 'ambient', tag: 'night' },
  });
  const url = send.mock.calls[0][0];
  expect(url.searchParams.get('page')).toBe('2');
  expect(url.searchParams.get('genre')).toBe('ambient');
  await expect(
    api('discovery_tracks_retrieve', { query: { unknown_filter: 'value' } }),
  ).rejects.toThrow('Unknown query parameter');
  expect(send).toHaveBeenCalledTimes(1);
});

it('retrieves authorized raster artwork through the existing transport without putting credentials in URLs', async () => {
  const credentials = makeSession();
  credentials.set({ access: 'private-access', refresh: 'private-refresh' });
  const send = vi.fn(
    async () =>
      new Response(new Uint8Array([1, 2, 3]), {
        headers: { 'content-type': 'image/png' },
      }),
  );
  const request = makeApi({ origin, credentials, send });
  const blob = await request('tracks_artwork_retrieve', {
    parameters: { id: 'track-id' },
    responseType: 'image',
  });
  expect(blob.type).toBe('image/png');
  expect(send.mock.calls[0][0].href).toBe(
    origin + '/api/v1/tracks/track-id/artwork/',
  );
  expect(send.mock.calls[0][1].headers.get('authorization')).toBe(
    'Bearer private-access',
  );
  send.mockResolvedValue(
    new Response('<svg></svg>', {
      headers: { 'content-type': 'image/svg+xml' },
    }),
  );
  await expect(
    request('tracks_artwork_retrieve', {
      parameters: { id: 'track-id' },
      responseType: 'image',
    }),
  ).rejects.toThrow('Expected safe raster artwork');
  await expect(
    request('tracks_retrieve', {
      parameters: { id: 'track-id' },
      responseType: 'image',
    }),
  ).rejects.toThrow('Unsupported response type');
});
