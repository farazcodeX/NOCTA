import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { apiOrigin } from '../../services/origin';
import { nextPage, uniqueResults } from '../discovery/data';
export const socialKey = (scope) => ['social', scope];
export const profilePath = (username) =>
  `/profiles/${encodeURIComponent(username)}`;
export const profileName = (profile) =>
  [profile.first_name, profile.last_name].filter(Boolean).join(' ').trim() ||
  profile.username;
export function validUsername(value) {
  return (
    typeof value === 'string' &&
    value.length > 0 &&
    value.length <= 150 &&
    /^[\p{L}\p{N}_@.+-]+$/u.test(value)
  );
}
export function useProfile(username, scope) {
  return useQuery({
    queryKey: [...socialKey(scope), 'profile', username],
    enabled: validUsername(username),
    staleTime: 0,
    queryFn: ({ signal }) =>
      authClient().request('users_retrieve', {
        parameters: { username },
        signal,
      }),
  });
}
export function useArtistHighlights(username, enabled) {
  return useQuery({
    queryKey: ['discovery', 'artist-highlights', username],
    enabled,
    queryFn: ({ signal }) =>
      authClient().anonymous('users_artist_highlights_retrieve', {
        parameters: { username },
        signal,
      }),
  });
}
export function useSocialCollection(
  operation,
  scope,
  parameters = {},
  query = {},
  enabled = true,
) {
  const origin = apiOrigin(
    import.meta.env.VITE_API_ORIGIN,
    window.location.origin,
  );
  const result = useInfiniteQuery({
    queryKey: [...socialKey(scope), operation, parameters, query],
    enabled,
    staleTime: 0,
    initialPageParam: 1,
    queryFn: async ({ pageParam, signal }) => {
      const page = await authClient().request(operation, {
        parameters,
        query: { ...query, page: pageParam, page_size: 12 },
        signal,
      });
      if (!Array.isArray(page?.results) || typeof page.count !== 'number')
        throw new Error('Unexpected collection response.');
      nextPage(page, operation, origin, parameters);
      return page;
    },
    getNextPageParam: (last, pages, previous) => {
      const next = nextPage(last, operation, origin, parameters);
      return next > previous ? next : undefined;
    },
  });
  return { ...result, items: uniqueResults(result.data?.pages) };
}
export async function refreshSocial(cache, scope) {
  if (session.scope() !== scope) return;
  await Promise.all([
    cache.invalidateQueries({ queryKey: socialKey(scope) }),
    cache.invalidateQueries({ queryKey: ['discovery'] }),
    cache.invalidateQueries({ queryKey: ['account'] }),
  ]);
}
export function socialProblem(error) {
  if (error?.status === 403)
    return 'This action is not permitted for this account.';
  if (error?.status === 404) return 'This profile is no longer available.';
  if (error?.status === 429)
    return 'Too many requests. Wait before trying again.';
  if (error?.status === 401) return 'Sign in again to continue.';
  return 'The change was not confirmed. Check your connection and try again.';
}
