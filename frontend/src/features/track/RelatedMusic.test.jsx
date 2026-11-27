import { afterEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RelatedMusic } from './RelatedMusic';

const { anonymous, player } = vi.hoisted(() => ({
  anonymous: vi.fn(),
  player: { play: vi.fn(), enqueue: vi.fn(), toggle: vi.fn() },
}));
vi.mock('../../authentication/client', async (original) => ({
  ...(await original()),
  authClient: () => ({ anonymous }),
}));
vi.mock('../playback/Player', () => ({ usePlayer: () => player }));

const song = {
  id: 'b',
  title: 'Night signal',
  duration: 69,
  artist_details: [{ name: 'Mira' }],
};
const page = (...results) => ({
  count: results.length,
  results,
  next: null,
  previous: null,
});

function setup(seed = 'a') {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 20000 } },
  });
  const tree = (id) => (
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <RelatedMusic seed={id} />
      </MemoryRouter>
    </QueryClientProvider>
  );
  const view = render(tree(seed));
  return { visit: (id) => view.rerender(tree(id)), client };
}
afterEach(() => {
  vi.resetAllMocks();
  delete player.track;
  delete player.playing;
});

it('requests one ranked page and uses the global play, toggle and enqueue actions', async () => {
  anonymous.mockResolvedValue(page({ id: 'a', title: 'Seed' }, song, song));
  const { visit } = setup();
  expect(screen.getByText('Loading related music')).toBeInTheDocument();
  const link = await screen.findByRole('link', { name: /Night signal/ });
  expect(link).toHaveAttribute('href', '/track/b');
  expect(screen.getByText('Mira · 1:09')).toBeVisible();
  expect(screen.queryByText('Seed')).toBeNull();
  expect(anonymous).toHaveBeenCalledExactlyOnceWith(
    'discovery_tracks_retrieve',
    {
      query: { mode: 'related', track: 'a', page: 1, page_size: 4 },
      signal: expect.any(AbortSignal),
    },
  );
  fireEvent.click(screen.getByLabelText('Play Night signal'));
  expect(player.play).toHaveBeenCalledWith(song);
  fireEvent.click(screen.getByLabelText('Add Night signal to queue'));
  expect(player.enqueue).toHaveBeenCalledWith(song);
  player.track = song;
  player.playing = true;
  visit('a');
  const pause = screen.getByLabelText('Pause Night signal');
  expect(pause).toHaveAttribute('aria-pressed', 'true');
  fireEvent.click(pause);
  expect(player.toggle).toHaveBeenCalledOnce();
});
it('retries a failed request and reports a genuine empty result', async () => {
  anonymous
    .mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValue(page());
  setup();
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Couldn’t load related tracks',
  );
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(await screen.findByText('No related tracks yet.')).toBeVisible();
  expect(anonymous).toHaveBeenCalledTimes(2);
});
it('cancels an old seed, ignores its late response and reuses the visited seed cache', async () => {
  let finish, signal;
  anonymous
    .mockImplementationOnce((_, options) => {
      signal = options.signal;
      return new Promise((resolve) => {
        finish = resolve;
      });
    })
    .mockResolvedValueOnce(page(song))
    .mockResolvedValueOnce(page());
  const { visit } = setup();
  visit('c');
  expect(signal.aborted).toBe(true);
  await screen.findByText(song.title);
  await act(async () => finish(page({ id: 'late', title: 'Late response' })));
  expect(screen.queryByText('Late response')).toBeNull();
  visit('d');
  expect(screen.queryByText(song.title)).toBeNull();
  await screen.findByText('No related tracks yet.');
  visit('c');
  expect(screen.getByText(song.title)).toBeVisible();
  expect(anonymous).toHaveBeenCalledTimes(3);
});
it('withdraws cached rows when a refresh loses access to the seed', async () => {
  anonymous
    .mockResolvedValueOnce(page(song))
    .mockRejectedValueOnce(Object.assign(new Error(), { status: 404 }));
  const { client } = setup();
  await screen.findByText(song.title);
  await act(() => client.invalidateQueries());
  await screen.findByText('Related music is unavailable for this track.');
  expect(screen.queryByText(song.title)).toBeNull();
});
