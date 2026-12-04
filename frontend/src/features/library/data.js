import {
  replaceEqualDeep,
  useInfiniteQuery,
  useQuery,
} from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { apiOrigin } from '../../services/origin';
import { nextPage, uniqueResults } from '../discovery/data';
import { historyOperation } from '../playback/history';
import { validId } from '../track/data';

export const libraryKey = (scope) => ['library', scope];
export const playlistKey = (scope, id) => [
  ...libraryKey(scope),
  'playlist',
  id,
];
export const libraryCollectionKey = (scope, operation, id) => [
  ...libraryKey(scope),
  operation,
  id ?? 'me',
];
export function useLibraryCollection(operation, scope, enabled = true, id) {
  const origin = apiOrigin(
    import.meta.env.VITE_API_ORIGIN,
    window.location.origin,
  );
  const parameters = id ? { id } : {};
  const accessSensitive =
    id || [historyOperation, 'me_playlists_shared_list'].includes(operation);
  const result = useInfiniteQuery({
    queryKey: libraryCollectionKey(scope, operation, id),
    enabled,
    staleTime: 0,
    ...(accessSensitive && { gcTime: 0, refetchOnWindowFocus: true }),
    refetchInterval: operation === 'me_playlists_shared_list' ? 30000 : false,
    initialPageParam: 1,
    queryFn: async ({ pageParam, signal }) => {
      const page = await authClient().request(operation, {
        parameters,
        query: { page: pageParam, page_size: 20 },
        signal,
      });
      if (!Array.isArray(page?.results))
        throw new Error('Unexpected collection response.');
      nextPage(page, operation, origin, parameters);
      return operation === historyOperation
        ? {
            ...page,
            results: page.results
              .filter((entry) => entry.track)
              .map((entry) => ({ ...entry, id: entry.track.id })),
          }
        : page;
    },
    getNextPageParam: (last, pages, previous) => {
      const next = nextPage(last, operation, origin, parameters);
      return next > previous ? next : undefined;
    },
  });
  return { ...result, items: uniqueResults(result.data?.pages) };
}
export function usePlaylist(id, scope, viewerId) {
  return useQuery({
    queryKey: playlistKey(scope, id),
    enabled: validId(id),
    refetchInterval: ({ state }) =>
      !state.error &&
      state.data?.can_edit_items &&
      state.data.owner !== viewerId
        ? 30000
        : false,
    staleTime: 0,
    gcTime: 0,
    refetchOnWindowFocus: true,
    structuralSharing: (previous, next) =>
      previous?.revision > next.revision
        ? previous
        : replaceEqualDeep(previous, next),
    queryFn: ({ signal }) =>
      authClient().request('playlists_retrieve', {
        parameters: { id },
        signal,
      }),
  });
}
export function message(error) {
  if (error?.status === 409)
    return 'This playlist changed elsewhere. The latest order is loaded. Review it before trying again.';
  if (error?.status === 403)
    return 'You do not have permission to change this playlist.';
  if (error?.status === 404) return 'This content is no longer available.';
  if (error?.status === 429)
    return 'Too many requests. Please wait before trying again.';
  if (error?.status === 400) {
    const details = error.details;
    return details && typeof details === 'object'
      ? Object.entries(details)
          .map(
            ([key, value]) =>
              `${key}: ${Array.isArray(value) ? value.join(' ') : typeof value === 'string' ? value : 'Check this value.'}`,
          )
          .join(' ')
      : 'Check your changes. The track may already be in this playlist or may be unavailable.';
  }
  return 'The change was not confirmed. Check your connection and refresh before trying again.';
}
export async function refreshLibrary(cache, scope) {
  if (session.scope() !== scope) return;
  await Promise.all([
    cache.invalidateQueries({ queryKey: libraryKey(scope) }),
    cache.invalidateQueries({ queryKey: ['discovery'] }),
    cache.invalidateQueries({ queryKey: ['track-detail'] }),
    cache.invalidateQueries({ queryKey: ['social', scope] }),
  ]);
}
// Never retry positional writes: a new revision can describe a different visible order.
export async function editItem({
  cache,
  scope,
  playlist,
  operation,
  track,
  position,
}) {
  if (session.scope() !== scope) throw new Error('Session changed.');
  try {
    return await authClient().request(operation, {
      parameters: { id: playlist.id },
      payload: {
        revision: playlist.revision,
        track,
        ...(position === undefined ? {} : { position }),
      },
    });
  } finally {
    await refreshLibrary(cache, scope);
  }
}
