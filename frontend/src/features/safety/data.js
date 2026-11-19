import { useEffect, useRef, useState } from 'react';
import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { apiOrigin } from '../../services/origin';
import { makeApi } from '../../services/api';
import { nextPage, uniqueResults } from '../discovery/data';

export const targets = {
  track: 'Track',
  playlist: 'Playlist',
  account: 'Account',
  comment: 'Comment',
  repost: 'Repost',
};
export const reasons = [
  'abuse',
  'copyright',
  'other',
  'harassment',
  'hate',
  'spam',
  'fraud',
  'impersonation',
  'unsafe',
  'inappropriate',
];
export const validId = (id) =>
  /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id || '');
export const origin = () =>
  apiOrigin(import.meta.env.VITE_API_ORIGIN, window.location.origin);
export const normalRequest = (operation, options) =>
  authClient().request(operation, options);
export const safetyKey = (scope, operation) => ['safety', scope, operation];
export const restrictedOperations = [
  'me_restrictions_list',
  'me_content_restrictions_list',
  'appeals_list',
  'appeals_retrieve',
  'appeals_create',
];
export function reviewClient(access, expired) {
  const send = makeApi({
    origin: origin(),
    credentials: { read: () => ({ access }) },
  });
  return async (operation, options) => {
    if (!restrictedOperations.includes(operation))
      throw new Error('Review access does not allow this operation.');
    try {
      return await send(operation, options);
    } catch (error) {
      if (error.status === 401) expired();
      throw error;
    }
  };
}
export function requestReview(payload, signal) {
  return makeApi({ origin: origin(), credentials: { read: () => null } })(
    'review_access_create',
    { payload, signal },
  );
}
export function useSafetyList({ scope, request }, operation) {
  const query = useInfiniteQuery({
    queryKey: safetyKey(scope, operation),
    initialPageParam: 1,
    retry: false,
    queryFn: async ({ pageParam, signal }) => {
      const data = await request(operation, {
        query: { page: pageParam, page_size: 12 },
        signal,
      });
      if (!Array.isArray(data?.results) || !Number.isInteger(data.count))
        throw new Error('Invalid collection.');
      nextPage(data, operation, origin());
      return data;
    },
    getNextPageParam: (page, pages, previous) => {
      const next = nextPage(page, operation, origin());
      return next > previous ? next : undefined;
    },
  });
  return { ...query, items: uniqueResults(query.data?.pages) };
}
export function useSafetyDetail({ scope, request }, operation, id) {
  return useQuery({
    queryKey: [...safetyKey(scope, operation), id],
    enabled: validId(id),
    retry: false,
    queryFn: ({ signal }) => request(operation, { parameters: { id }, signal }),
  });
}
export function safetyError(error, validation) {
  if (error?.status === 400)
    return validation || 'Check the information you entered and try again.';
  if (error?.status === 401)
    return 'Your access expired. Sign in again to continue.';
  if (error?.status === 403)
    return 'This action is unavailable with your current account access.';
  if (error?.status === 404) return 'This record is unavailable.';
  if (error?.status === 409)
    return 'A submission already exists. Check your history for the existing record.';
  if (error?.status === 429)
    return 'Too many requests. Wait before trying again.';
  return 'The request could not be confirmed. Check your connection and try again.';
}
export function useSafetyWrite() {
  const lock = useRef(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [now, setNow] = useState(Date.now);
  const until =
    error?.status === 429
      ? error.receivedAt + (error.waitSeconds ?? 60) * 1000
      : 0;
  const wait = Math.max(0, Math.ceil((until - now) / 1000));
  useEffect(() => {
    if (!until) return;
    const timer = setInterval(() => {
      const current = Date.now();
      setNow(current);
      if (current >= until) clearInterval(timer);
    }, 1000);
    return () => clearInterval(timer);
  }, [until]);
  useEffect(() => () => lock.current?.abort(), []);
  async function run(work) {
    if (lock.current || Date.now() < until) return;
    const controller = new AbortController();
    lock.current = controller;
    setBusy(true);
    setError(null);
    try {
      const result = await work(controller.signal);
      return controller.signal.aborted ? undefined : result;
    } catch (failure) {
      if (!controller.signal.aborted) {
        setNow(Date.now());
        setError(failure);
      }
    } finally {
      lock.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  return { busy, error, wait, run };
}
