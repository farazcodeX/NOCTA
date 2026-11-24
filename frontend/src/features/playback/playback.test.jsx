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
      <button onClick={() => player.seek(12)}>Seek</button>
      <button onClick={() => player.play({ ...track, id: 'second' })}>
        Switch
      </button>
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
  vi.useRealTimers();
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

function setupRenewal() {
  vi.useFakeTimers();
  session.set({ access: 'access', refresh: 'refresh' });
  let issued = 0;
  request.mockImplementation(async (name, options) => {
    if (name === 'tracks_retrieve')
      return { ...track, id: options.parameters.id };
    if (name === 'tracks_playback_ticket_create')
      return {
        url: `/api/v1/tracks/${options.parameters.id}/stream/?ticket=sample-${++issued}`,
        expires_in: 60,
      };
    return { peaks: [] };
  });
  const view = render(
    <PlayerProvider>
      <Controls />
    </PlayerProvider>,
  );
  return { ...view, audio: view.container.querySelector('audio') };
}
const grants = () =>
  request.mock.calls.filter(
    ([name]) => name === 'tracks_playback_ticket_create',
  );
const advance = (ms) => act(async () => vi.advanceTimersByTimeAsync(ms));
const click = (name) =>
  act(async () => fireEvent.click(screen.getByText(name)));

it('warms one ticket at the expiry margin without pausing or replacing healthy audio', async () => {
  const { audio } = setupRenewal();
  await click('Start');
  fireEvent.loadedMetadata(audio);
  fireEvent.playing(audio);
  const loads = audio.load.mock.calls.length;
  await advance(49_999);
  expect(grants()).toHaveLength(1);
  await advance(1);
  expect(grants()).toHaveLength(2);
  expect(grants()[1][1].payload).toEqual({ ticket: 'sample-1' });
  expect(audio).toHaveAttribute('src', expect.stringContaining('sample-1'));
  expect(audio.load).toHaveBeenCalledTimes(loads);
  expect(audio.pause).toHaveBeenCalledTimes(1);
  await advance(11_000);
  await click('Seek');
  expect(grants()).toHaveLength(2);
  expect(audio).toHaveAttribute('src', expect.stringContaining('sample-2'));
  fireEvent.loadedMetadata(audio);
  expect(audio.currentTime).toBe(12);
});

it('preserves the current source on a transient failure and keeps one scheduled retry after visibility changes', async () => {
  const { audio, unmount } = setupRenewal();
  await click('Start');
  request.mockRejectedValueOnce({ status: 429, waitSeconds: 4 });
  await advance(50_000);
  expect(grants()).toHaveLength(2);
  expect(audio).toHaveAttribute('src', expect.stringContaining('sample-1'));
  expect(screen.getByLabelText('Player error')).toBeEmptyDOMElement();
  fireEvent(document, new Event('visibilitychange'));
  fireEvent(document, new Event('visibilitychange'));
  await advance(3999);
  expect(grants()).toHaveLength(2);
  await advance(1);
  expect(grants()).toHaveLength(3);
  expect(audio).toHaveAttribute('src', expect.stringContaining('sample-1'));
  unmount();
  await advance(120_000);
  expect(grants()).toHaveLength(3);
});

it('coalesces a delayed renewal with a seek and aborts a stale response on track change', async () => {
  const { audio } = setupRenewal();
  await click('Start');
  let complete;
  request.mockImplementationOnce(
    () =>
      new Promise((resolve) => {
        complete = resolve;
      }),
  );
  await advance(61_000);
  fireEvent(document, new Event('visibilitychange'));
  await click('Seek');
  await click('Seek');
  expect(grants()).toHaveLength(2);
  const signal = grants()[1][1].signal;
  await click('Switch');
  expect(signal.aborted).toBe(true);
  await act(async () =>
    complete({
      url: `/api/v1/tracks/${track.id}/stream/?ticket=stale`,
      expires_in: 60,
    }),
  );
  expect(audio).toHaveAttribute('src', expect.stringContaining('/second/'));
});

it('recovers after suspension with a bounded new start when renewal proof is too old', async () => {
  const { audio } = setupRenewal();
  await click('Start');
  audio.currentTime = 18;
  vi.setSystemTime(Date.now() + 130_000);
  await act(async () => fireEvent.error(audio));
  expect(grants()).toHaveLength(2);
  expect(grants()[1][1]).not.toHaveProperty('payload');
  expect(audio).toHaveAttribute('src', expect.stringContaining('sample-2'));
  fireEvent.loadedMetadata(audio);
  expect(audio.currentTime).toBe(18);
});

it('stops playback on explicit renewal authorization denial', async () => {
  const { audio } = setupRenewal();
  await click('Start');
  request.mockRejectedValueOnce({ status: 403 });
  await advance(50_000);
  expect(grants()).toHaveLength(2);
  expect(audio).not.toHaveAttribute('src');
  expect(screen.getByLabelText('Player error')).toHaveTextContent(
    'Track unavailable.',
  );
});
