import { useInfiniteQuery } from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { apiOrigin } from '../../services/origin';
import { nextPageUrl } from '../../utils/pagination';
import contract from '../../services/operations.json';

export const categories = ['all', 'track', 'artist', 'profile', 'playlist'];
export const orders = ['relevance', 'recent', 'oldest', 'popular', 'trending'];
export function searchState(params) {
  const type = categories.includes(params.get('type'))
    ? params.get('type')
    : 'all';
  return {
    q: (params.get('q') || '').slice(0, 200),
    type,
    ordering:
      type === 'track' && orders.includes(params.get('ordering'))
        ? params.get('ordering')
        : 'relevance',
    ...(type === 'track' && params.get('genre')
      ? { genre: params.get('genre').slice(0, 80) }
      : {}),
    ...(type === 'track' && params.get('tag')
      ? { tag: params.get('tag').slice(0, 40) }
      : {}),
  };
}
export function queryProblem(text) {
  const q = text.normalize('NFKC').trim();
  if (!q) return 'Search for tracks, artists, profiles or playlists.';
  if (q.length < 2) return 'Enter at least 2 characters.';
  if (
    q.length > 200 ||
    q.split(/\s+/).length > 12 ||
    [...q].some((char) => char.charCodeAt(0) < 32)
  )
    return 'Use up to 200 characters and 12 words, without control characters.';
  return null;
}
export function nextPage(page, operation, origin, parameters = {}) {
  const href = nextPageUrl(page.next, origin);
  if (!href) return undefined;
  const url = new URL(href);
  const expected = contract.operations[operation].path.replace(
    /\{([^}]+)\}/g,
    (_, key) => encodeURIComponent(parameters[key]),
  );
  if (url.pathname !== expected) throw new Error('Unexpected pagination path.');
  const number = Number(url.searchParams.get('page'));
  if (!Number.isSafeInteger(number) || number < 2 || number > 100000)
    throw new Error('Invalid pagination page.');
  return number;
}
export function uniqueResults(pages = []) {
  const seen = new Set();
  return pages
    .flatMap((page) => page.results)
    .filter((item) => {
      const key = item.entity_id
        ? `${item.kind}:${item.entity_id}`
        : item.id || item.name;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
}
export function useCollection(
  operation,
  query = {},
  enabled = true,
  size = 12,
  scope,
) {
  const origin = apiOrigin(
    import.meta.env.VITE_API_ORIGIN,
    window.location.origin,
  );
  const result = useInfiniteQuery({
    queryKey: [
      'discovery',
      operation,
      query,
      size,
      ...(scope === undefined ? [] : [scope]),
    ],
    initialPageParam: 1,
    enabled,
    queryFn: async ({ pageParam, signal }) => {
      const client = authClient();
      const fetchPage = scope === undefined ? client.anonymous : client.request;
      const page = await fetchPage(operation, {
        query: { ...query, page: pageParam, page_size: size },
        signal,
      });
      if (!Array.isArray(page?.results) || typeof page.count !== 'number')
        throw new Error('Unexpected collection response.');
      nextPage(page, operation, origin);
      return page;
    },
    getNextPageParam: (last, pages, lastPage) => {
      const next = nextPage(last, operation, origin);
      return next && next > lastPage ? next : undefined;
    },
  });
  return { ...result, items: uniqueResults(result.data?.pages) };
}
