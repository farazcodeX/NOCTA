import { useSyncExternalStore } from 'react';
import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { useViewer } from '../track/data';
import { nextPage, uniqueResults } from '../discovery/data';
import { apiOrigin } from '../../services/origin';
const subscribe = (changed) => {
  document.addEventListener('visibilitychange', changed);
  window.addEventListener('online', changed);
  window.addEventListener('offline', changed);
  return () => {
    document.removeEventListener('visibilitychange', changed);
    window.removeEventListener('online', changed);
    window.removeEventListener('offline', changed);
  };
};
const foreground = () =>
  document.visibilityState !== 'hidden' && navigator.onLine;
export const notificationKey = (scope) => ['notifications', scope];
export function useUnreadCount(poll = false) {
  const viewer = useViewer();
  const active = useSyncExternalStore(subscribe, foreground, () => false);
  return useQuery({
    queryKey: [...notificationKey(viewer.scope), 'count'],
    enabled: viewer.signedIn && active,
    queryFn: ({ signal }) =>
      authClient().request('notifications_unread_count_retrieve', { signal }),
    staleTime: 30_000,
    refetchOnMount: poll ? true : 'always',
    refetchInterval: poll && active ? 60_000 : false,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
    retry: false,
  });
}
export function useNotifications(scope, status, category) {
  const origin = apiOrigin(
    import.meta.env.VITE_API_ORIGIN,
    window.location.origin,
  );
  const result = useInfiniteQuery({
    queryKey: [...notificationKey(scope), 'list', status, category],
    initialPageParam: 1,
    enabled: !!session.read(),
    staleTime: 0,
    refetchOnWindowFocus: true,
    queryFn: async ({ pageParam, signal }) => {
      const data = await authClient().request('notifications_list', {
        query: { status, category, page: pageParam, page_size: 12 },
        signal,
      });
      if (!Array.isArray(data?.results) || !Number.isInteger(data.count))
        throw new Error('Invalid notification collection.');
      nextPage(data, 'notifications_list', origin);
      return data;
    },
    getNextPageParam: (last, pages, previous) => {
      const next = nextPage(last, 'notifications_list', origin);
      return next > previous ? next : undefined;
    },
  });
  return { ...result, items: uniqueResults(result.data?.pages) };
}
export function useNotificationRead(scope) {
  const cache = useQueryClient();
  return useMutation({
    mutationKey: [...notificationKey(scope), 'read'],
    mutationFn: async ({ id, before }) => {
      if (session.scope() !== scope || !session.read())
        throw new Error('Session changed.');
      const result = await authClient().request(
        id ? 'notifications_create' : 'notifications_read_all_create',
        id ? { parameters: { id } } : { payload: { before } },
      );
      if (session.scope() !== scope) throw new Error('Session changed.');
      return result;
    },
    onSettled: async () => {
      if (session.scope() === scope)
        await cache.invalidateQueries({ queryKey: notificationKey(scope) });
    },
  });
}
export const notificationVerbs = {
  follow: 'started following you',
  like: 'liked your track',
  comment: 'commented on your track',
  repost: 'reposted your track',
  publish_track: 'published a new track',
  publish_playlist: 'published a playlist',
};
export function notificationDestination(item) {
  if (item.track)
    return `/track/${item.track}${item.comment ? `?comment=${item.comment}#discussion-heading` : ''}`;
  if (item.playlist) return `/playlists/${item.playlist}`;
  return `/profiles/${encodeURIComponent(item.actor_name)}`;
}
