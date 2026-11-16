import contract from '../../services/operations.json';
import { apiOrigin } from '../../services/origin';
export const playbackOrigin = () =>
  apiOrigin(import.meta.env.VITE_API_ORIGIN, window.location.origin);
export function streamUrl(id, ticket) {
  const path = contract.operations.tracks_stream_retrieve.path.replace(
    '{id}',
    encodeURIComponent(id),
  );
  const expected = new URL(path, playbackOrigin());
  if (!ticket) return expected.href;
  const value = new URL(ticket, playbackOrigin());
  if (
    value.origin !== expected.origin ||
    value.pathname !== expected.pathname ||
    value.username ||
    value.password ||
    value.hash ||
    !value.searchParams.get('ticket') ||
    [...value.searchParams.keys()].some((key) => key !== 'ticket')
  )
    throw new Error('Invalid media response.');
  return value.href;
}
export function readPreferences() {
  try {
    const data = JSON.parse(localStorage.getItem('nocta-playback') || '{}');
    return {
      volume: Number.isFinite(data.volume)
        ? Math.max(0, Math.min(1, data.volume))
        : 1,
      ids: Array.isArray(data.ids)
        ? [
            ...new Set(
              data.ids.filter((id) =>
                /^[a-f\d]{8}-[a-f\d]{4}-[a-f\d]{4}-[a-f\d]{4}-[a-f\d]{12}$/i.test(
                  id,
                ),
              ),
            ),
          ].slice(0, 100)
        : [],
    };
  } catch {
    return { volume: 1, ids: [] };
  }
}
export function adjacent(
  queue,
  id,
  direction,
  repeat,
  shuffle,
  random = Math.random,
) {
  if (!queue.length) return null;
  const index = queue.findIndex((track) => track.id === id);
  if (shuffle && queue.length > 1) {
    const choices = queue.filter((track) => track.id !== id);
    return choices[Math.floor(random() * choices.length)];
  }
  const next = index + direction;
  return (
    queue[next] ||
    (repeat === 'all' ? queue[(next + queue.length) % queue.length] : null)
  );
}
