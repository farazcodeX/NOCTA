import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react';
import { beforeEach, afterEach, expect, it, vi } from 'vitest';
import { PlayerProvider, usePlayer } from './Player';
import { adjacent, readPreferences, streamUrl } from './media';
import { session } from '../../authentication/session';
const request = vi.hoisted(() => vi.fn());
vi.mock('../../authentication/client', () => ({
  authClient: () => ({ request }),
}));
const track = {
  id: '44444444-4444-4444-8444-000000000001',
  title: 'Night',
  duration: 40,
};
function Controls() {
  const player = usePlayer();
  return (
    <>
      <button onClick={() => player.play(track)}>Start</button>
      <button
        onClick={() =>
          player.enqueue({
            ...track,
            id: '44444444-4444-4444-8444-000000000002',
          })
        }
      >
        Add
      </button>
      <button onClick={player.clear}>Clear</button>
      <output aria-label="Queue count">{player.queue.length}</output>
      <output aria-label="Player error">{player.error}</output>
    </>
  );
}
beforeEach(() => {
  localStorage.clear();
  session.forget();
  request.mockReset();
  vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => {});
  vi.spyOn(HTMLMediaElement.prototype, 'load').mockImplementation(() => {});
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue();
  request.mockImplementation(async (name) =>
    name === 'tracks_retrieve' ? track : { peaks: [0.2, 0.5] },
  );
});
afterEach(() => {
  session.forget();
});
it('validates ticket origin, path and query before assigning a media source', () => {
  expect(
    streamUrl(track.id, `/api/v1/tracks/${track.id}/stream/?ticket=opaque`),
  ).toContain('ticket=opaque');
  for (const url of [
    'https://evil.test/stream/?ticket=x',
    `/api/v1/tracks/other/stream/?ticket=x`,
    `/api/v1/tracks/${track.id}/stream/?ticket=x&access=x`,
  ])
    expect(() => streamUrl(track.id, url)).toThrow();
});
it('bounds persisted preferences and drops non-ID queue entries', () => {
  localStorage.setItem(
    'nocta-playback',
    JSON.stringify({ volume: 4, ids: [track.id, track.id, 'secret'] }),
  );
  expect(readPreferences()).toEqual({ volume: 1, ids: [track.id] });
  localStorage.setItem('nocta-playback', '{');
  expect(readPreferences().ids).toEqual([]);
});
it('selects sequential, repeated and shuffled neighbors without repeating the current shuffled track', () => {
  const queue = [{ id: 'a' }, { id: 'b' }, { id: 'c' }];
  expect(adjacent(queue, 'c', 1, 'off', false)).toBeNull();
  expect(adjacent(queue, 'c', 1, 'all', false)).toEqual({ id: 'a' });
  expect(adjacent(queue, 'a', 1, 'off', true, () => 0)).toEqual({ id: 'b' });
});
it('owns one audio element, clears playback and cancels work on logout', async () => {
  session.set({ access: 'access', refresh: 'refresh' });
  request.mockImplementation(async (name) =>
    name === 'tracks_retrieve'
      ? track
      : name === 'tracks_playback_ticket_create'
        ? {
            url: `/api/v1/tracks/${track.id}/stream/?ticket=opaque`,
            expires_in: 60,
          }
        : { peaks: [] },
  );
  const { container } = render(
    <PlayerProvider>
      <Controls />
    </PlayerProvider>,
  );
  fireEvent.click(screen.getByText('Start'));
  await waitFor(() =>
    expect(container.querySelector('audio')).toHaveAttribute(
      'src',
      expect.stringContaining('ticket=opaque'),
    ),
  );
  expect(container.querySelectorAll('audio')).toHaveLength(1);
  await waitFor(() =>
    expect(screen.getByLabelText('Queue count')).toHaveTextContent('1'),
  );
  expect(localStorage.getItem('nocta-playback') || '').not.toMatch(
    /opaque|access|refresh/,
  );
  act(() => session.forget());
  expect(container.querySelector('audio')).not.toHaveAttribute('src');
  expect(screen.getByLabelText('Queue count')).toHaveTextContent('0');
  expect(
    request.mock.calls.every(([, options]) => options.signal.aborted),
  ).toBe(true);
});
it('a response arriving after logout cannot start playback', async () => {
  let finish;
  request.mockImplementation(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  const { container } = render(
    <PlayerProvider>
      <Controls />
    </PlayerProvider>,
  );
  fireEvent.click(screen.getByText('Start'));
  act(() => session.forget());
  await act(async () => finish(track));
  expect(container.querySelector('audio')).not.toHaveAttribute('src');
});
it('hides resource distinctions and does not surface raw server messages', async () => {
  request.mockRejectedValue({
    status: 404,
    message: 'private storage credentials',
  });
  render(
    <PlayerProvider>
      <Controls />
    </PlayerProvider>,
  );
  fireEvent.click(screen.getByText('Start'));
  await waitFor(() =>
    expect(screen.getByLabelText('Player error')).toHaveTextContent(
      'Track unavailable.',
    ),
  );
  expect(document.body).not.toHaveTextContent('credentials');
});
