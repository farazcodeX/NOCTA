import { act, renderHook } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import {
  requestReview,
  reviewClient,
  safetyError,
  useSafetyWrite,
} from './data';

afterEach(() => {
  session.forget();
  vi.unstubAllGlobals();
});

it('requests review with no bearer, then uses the restricted credential only on review operations', async () => {
  session.set({ access: 'ordinary', refresh: 'ordinary-refresh' });
  const fetch = vi.fn(async () => Response.json({ access: 'review' }));
  vi.stubGlobal('fetch', fetch);
  const issued = await requestReview({
    username: 'owner',
    password: 'fixture',
  });
  expect(fetch.mock.calls[0][1].headers.has('Authorization')).toBe(false);
  const review = reviewClient(issued.access, vi.fn());
  await review('me_restrictions_list');
  expect(fetch.mock.calls[1][1].headers.get('Authorization')).toBe(
    'Bearer review',
  );
  await authClient().request('me_retrieve');
  expect(fetch.mock.calls[2][1].headers.get('Authorization')).toBe(
    'Bearer ordinary',
  );
  for (const operation of [
    'tracks_list',
    'reports_create',
    'auth_refresh_create',
    'staff_appeals_list',
  ])
    await expect(review(operation)).rejects.toThrow(
      'Review access does not allow',
    );
  expect(fetch).toHaveBeenCalledTimes(3);
  expect(session.read().access).toBe('ordinary');
});

it('ends restricted access on 401 without attempting refresh', async () => {
  const fetch = vi.fn(async () => Response.json({}, { status: 401 }));
  vi.stubGlobal('fetch', fetch);
  const expired = vi.fn();
  await expect(
    reviewClient('review', expired)('appeals_list'),
  ).rejects.toMatchObject({ status: 401 });
  expect(expired).toHaveBeenCalledOnce();
  expect(fetch).toHaveBeenCalledOnce();
});

it('keeps server internals out of permission and rate-limit feedback', () => {
  expect(safetyError({ status: 403, message: 'internal fixture' })).toMatch(
    /current account access/,
  );
  expect(safetyError({ status: 429, message: 'private' })).toMatch(
    /Wait before/,
  );
  expect(safetyError({ status: 409 })).toMatch(/already exists/);
});

it('serializes writes and honors the server cooldown after a 429', async () => {
  const { result } = renderHook(useSafetyWrite);
  const work = vi.fn();
  await act(async () => {
    const first = result.current.run(
      work.mockRejectedValue({
        status: 429,
        receivedAt: Date.now(),
        waitSeconds: 20,
      }),
    );
    await result.current.run(work);
    await first;
  });
  expect(work).toHaveBeenCalledOnce();
  expect(result.current.wait).toBeGreaterThan(0);
  await act(async () => result.current.run(work));
  expect(work).toHaveBeenCalledOnce();
});
