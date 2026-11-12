import { useSyncExternalStore } from 'react';
import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { session } from '../../authentication/session';
import { authClient } from '../../authentication/client';
import { apiOrigin } from '../../services/origin';
import { nextPage, uniqueResults } from '../discovery/data';

export const validId = (id) =>
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(
    id || '',
  );
export const detailKey = (id, scope) => ['track-detail', id, scope];
export function useViewer() {
  const scope = useSyncExternalStore(session.listen, session.scope, () => 0);
  return { scope, signedIn: !!session.read() };
}
export function useTrack(id, scope) {
  return useQuery({
    networkMode: 'always',
    queryKey: detailKey(id, scope),
    enabled: validId(id),
    staleTime: 0,
    refetchOnWindowFocus: true,
    queryFn: ({ signal }) =>
      authClient().request('tracks_retrieve', { parameters: { id }, signal }),
  });
}
export function useComments(id, scope, ordering) {
  const origin = apiOrigin(
    import.meta.env.VITE_API_ORIGIN,
    window.location.origin,
  );
  const result = useInfiniteQuery({
    networkMode: 'always',
    queryKey: ['track-comments', id, scope, ordering],
    initialPageParam: 1,
    queryFn: async ({ pageParam, signal }) => {
      const page = await authClient().request('tracks_comments_list', {
        parameters: { id },
        query: { ordering, page: pageParam, page_size: 10 },
        signal,
      });
      if (!Array.isArray(page?.results) || typeof page.count !== 'number')
        throw new Error('Unexpected comments response.');
      nextPage(page, 'tracks_comments_list', origin, { id });
      return page;
    },
    getNextPageParam: (last, pages, previous) => {
      const next = nextPage(last, 'tracks_comments_list', origin, { id });
      return next > previous ? next : undefined;
    },
  });
  return { ...result, items: uniqueResults(result.data?.pages) };
}
export function timestampMs(text, duration) {
  if (!text.trim()) return null;
  const match = /^(\d{1,3}):([0-5]\d)(?:\.(\d{1,3}))?$/.exec(text.trim());
  if (!match)
    throw new Error('Use minutes:seconds, for example 1:32 or 1:32.250.');
  const value =
    (Number(match[1]) * 60 + Number(match[2])) * 1000 +
    Number((match[3] || '').padEnd(3, '0'));
  if (value > 3600000 || (Number.isFinite(duration) && value > duration * 1000))
    throw new Error('The timestamp must be within the track’s duration.');
  return value;
}
export function clock(ms) {
  if (!Number.isSafeInteger(ms) || ms < 0) return null;
  const seconds = Math.floor(ms / 1000);
  const fraction = ms % 1000;
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}${fraction ? '.' + String(fraction).padStart(3, '0').replace(/0+$/, '') : ''}`;
}
export function dateLabel(value) {
  const date = new Date(value);
  return value && Number.isFinite(date.getTime())
    ? new Intl.DateTimeFormat(undefined, {
        dateStyle: 'medium',
        timeStyle: 'short',
      }).format(date)
    : null;
}
