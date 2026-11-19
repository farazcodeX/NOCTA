import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import {
  useInfiniteQuery,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { nextPage, uniqueResults } from '../discovery/data';
import { apiOrigin } from '../../services/origin';
export const studioKey = (scope) => ['studio', scope];
export const pending = [
  'initialized',
  'receiving',
  'uploaded',
  'queued',
  'processing',
];
export function current(scope) {
  if (!session.read() || session.scope() !== scope)
    throw new Error('Session changed. Sign in again.');
}
const snapshot = () =>
  document.visibilityState !== 'hidden' && navigator.onLine;
const listen = (fn) => {
  document.addEventListener('visibilitychange', fn);
  window.addEventListener('online', fn);
  window.addEventListener('offline', fn);
  return () => {
    document.removeEventListener('visibilitychange', fn);
    window.removeEventListener('online', fn);
    window.removeEventListener('offline', fn);
  };
};
export const useForeground = () =>
  useSyncExternalStore(listen, snapshot, () => false);
export function useStudioQuery(
  scope,
  key,
  operation,
  options = {},
  enabled = true,
) {
  return useQuery({
    queryKey: [...studioKey(scope), key, options.parameters?.id ?? options],
    enabled: !!session.read() && enabled,
    retry: false,
    staleTime: 30000,
    queryFn: ({ signal }) =>
      authClient().request(operation, { ...options, signal }),
  });
}
export function useStudioCollection(scope, operation, query = {}) {
  const origin = apiOrigin(
    import.meta.env.VITE_API_ORIGIN,
    window.location.origin,
  );
  const result = useInfiniteQuery({
    queryKey: [...studioKey(scope), operation, query],
    initialPageParam: 1,
    retry: false,
    staleTime: 30000,
    queryFn: async ({ pageParam, signal }) => {
      const data = await authClient().request(operation, {
        query: { ...query, page: pageParam, page_size: 12 },
        signal,
      });
      if (!Array.isArray(data?.results) || !Number.isInteger(data.count))
        throw new Error('Invalid collection.');
      nextPage(data, operation, origin);
      return data;
    },
    getNextPageParam: (last, pages, previous) => {
      const next = nextPage(last, operation, origin);
      return next > previous ? next : undefined;
    },
  });
  return { ...result, items: uniqueResults(result.data?.pages) };
}
export function useUploadStatus(scope, id) {
  const foreground = useForeground();
  const attempts = useRef(0);
  return useQuery({
    queryKey: [...studioKey(scope), 'upload', id],
    enabled: !!id && foreground,
    retry: false,
    staleTime: 60000,
    refetchOnWindowFocus: false,
    queryFn: ({ signal }) => {
      attempts.current++;
      return authClient().request('uploads_retrieve', {
        parameters: { id },
        signal,
      });
    },
    refetchInterval: (query) =>
      pollDelay(query.state, foreground, attempts.current),
    refetchIntervalInBackground: false,
  });
}
export function pollDelay(
  state,
  visible = true,
  attempts = Math.max(0, (state.dataUpdateCount || 1) - 1),
) {
  if (!visible || (state.data && !pending.includes(state.data.state)))
    return false;
  const retryAt =
    state.error?.status === 429
      ? state.error.receivedAt + (state.error.waitSeconds ?? 3600) * 1000
      : 0;
  return Math.max(
    Math.min(
      15000 * 2 ** Math.min(attempts + (state.errorUpdateCount || 0), 5),
      300000,
    ),
    retryAt - Date.now(),
  );
}
export function useWriteGate(observedError = null) {
  const [error, setError] = useState(null);
  const [now, setNow] = useState(Date.now);
  const failure = observedError || error;
  useEffect(() => {
    if (failure?.status !== 429) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [failure]);
  const wait =
    failure?.status === 429
      ? Math.max(
          0,
          Math.ceil(
            ((failure.receivedAt || now) +
              (failure.waitSeconds ?? 3600) * 1000 -
              now) /
              1000,
          ),
        )
      : 0;
  return { error, setError, wait };
}
export function problem(error) {
  if (error?.name === 'AbortError')
    return 'Transfer stopped. Check the server session before starting again.';
  if (error?.status === 429)
    return 'Too many requests. Wait before trying again.';
  if (error?.status === 401)
    return 'Your session ended. Sign in again; files are not restored automatically.';
  if (error?.status === 403)
    return 'This operation is not permitted. Check verification, ownership and account restrictions.';
  if (error?.status === 404)
    return 'This track or upload is no longer available to this account.';
  if (error?.status === 409)
    return 'The upload state changed or another operation is pending. Refresh its status before continuing.';
  if (error?.status === 400) {
    const details = error.details;
    if (details && typeof details === 'object')
      return Object.entries(details)
        .map(
          ([key, value]) =>
            `${key}: ${Array.isArray(value) ? value.join(' ') : typeof value === 'string' ? value : 'Check this value.'}`,
        )
        .join(' ');
  }
  return 'The operation was not confirmed. Refresh the server state before retrying; do not create another draft blindly.';
}
export function bytes(value) {
  if (!Number.isFinite(value)) return 'Unknown';
  return `${(value / 1048576).toFixed(value < 1048576 ? 2 : 1)} MiB`;
}
export function validateAudio(file, settings) {
  if (!file || !file.size) return 'Choose a nonempty audio file.';
  if (!/\.(mp3|wav|flac|aac|m4a|ogg|opus)$/i.test(file.name))
    return 'Choose MP3, WAV, FLAC, AAC, M4A, Ogg Vorbis or Opus.';
  if (file.size > settings.max_audio_bytes)
    return `The configured original-file limit is ${bytes(settings.max_audio_bytes)}.`;
  return '';
}
export function validateMetadata(values) {
  if (!values.title.trim() || values.title.trim().length > 200)
    return 'Enter a title of 1–200 characters.';
  if (values.description.length > 10000)
    return 'Description is limited to 10,000 characters.';
  if (values.genre.trim().toLowerCase().length > 80)
    return 'Genre is limited to 80 characters.';
  const tags = values.tags
    .split(',')
    .map((t) => t.trim())
    .filter(Boolean);
  if (tags.length > 20 || tags.some((t) => t.length > 40))
    return 'Use at most 20 tags, each at most 40 characters.';
  return '';
}
export function useRefreshStudio(scope) {
  const cache = useQueryClient();
  return async (id, publicChange = false) => {
    if (session.scope() !== scope) return;
    await Promise.all([
      cache.invalidateQueries({
        queryKey: [...studioKey(scope), 'me_tracks_list'],
      }),
      cache.invalidateQueries({ queryKey: [...studioKey(scope), 'track', id] }),
      cache.invalidateQueries({
        queryKey: [...studioKey(scope), 'me_uploads_list'],
      }),
      cache.invalidateQueries({ queryKey: ['track-detail', id, scope] }),
      cache.invalidateQueries({ queryKey: ['account'] }),
      cache.invalidateQueries({ queryKey: ['library', scope] }),
      ...(publicChange
        ? [
            cache.invalidateQueries({ queryKey: ['discovery'] }),
            cache.invalidateQueries({ queryKey: ['social', scope] }),
            cache.invalidateQueries({ queryKey: ['notifications', scope] }),
          ]
        : []),
    ]);
  };
}
export function activeRestriction(rows, kind, track) {
  return rows.some(
    (r) =>
      !r.ended_at &&
      (!r.expires_at || Date.parse(r.expires_at) > Date.now()) &&
      (r.kind === kind ||
        (track ? r.kind === 'quarantine' : r.kind === 'suspend')) &&
      (!track || r.track === track),
  );
}
