import { afterEach, expect, it, vi } from 'vitest';
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import TrackDetail from './TrackDetail';
import { clock, dateLabel, timestampMs } from './data';
import { session } from '../../authentication/session';
import { TrackCard, SearchResult } from '../discovery/Collection';
import { RequestFailure } from '../../services/failure';
const { request } = vi.hoisted(() => ({ request: vi.fn() }));
vi.mock('../../authentication/client', async (original) => ({
  ...(await original()),
  authClient: () => ({ request, anonymous: request }),
}));
const id = '44444444-4444-4444-8444-000000000001';
const track = {
  id,
  title: 'Test title',
  description: 'Real description',
  genre: 'ambient',
  duration: 125,
  visibility: 'public',
  status: 'published',
  audio_state: 'ready',
  tags: ['night'],
  artist_details: [{ id: 'artist', name: 'Artist Name' }],
  social: { reposted: false, reposts_count: 2, comments_count: 1 },
};
const comment = {
  id: 'comment',
  author: 'Actual author',
  body: 'Actual body',
  timestamp_ms: 92250,
  created_at: '2026-11-12T12:00:00Z',
};
const empty = { count: 0, next: null, results: [] };
function setup(value = track, url = `/track/${id}`) {
  request.mockImplementation(async (operation) =>
    operation === 'tracks_retrieve'
      ? value
      : operation === 'tracks_comments_list'
        ? { count: 1, next: null, results: [comment] }
        : empty,
  );
  const cache = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  render(
    <QueryClientProvider client={cache}>
      <MemoryRouter initialEntries={[url]}>
        <Routes>
          <Route path="/track/:trackId" element={<TrackDetail />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return cache;
}
afterEach(() => {
  session.forget();
  request.mockReset();
});
it('parses canonical millisecond timestamps and preserves precision without playback', () => {
  expect(timestampMs('1:32.25', 100)).toBe(92250);
  expect(timestampMs('', 100)).toBeNull();
  expect(clock(92250)).toBe('1:32.25');
  expect(clock(0)).toBe('0:00');
  expect(clock(null)).toBeNull();
  expect(dateLabel('bad')).toBeNull();
  for (const value of ['1:60', '-1:00', '0.5', '1000:00', '2:00'])
    expect(() => timestampMs(value, 100)).toThrow();
});
it('renders metadata, named artists, missing cover, comments and informational timestamps', async () => {
  setup();
  await screen.findByRole('heading', { name: 'Test title' });
  expect(screen.getByRole('link', { name: 'Artist Name' })).toHaveAttribute(
    'href',
    '/discover?artist=artist',
  );
  expect(screen.getByText('2:05')).toBeInTheDocument();
  expect(screen.getByText('Real description')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: '#night' })).toHaveAttribute(
    'href',
    '/discover?tag=night',
  );
  expect(await screen.findByText('Actual body')).toBeInTheDocument();
  expect(screen.getByLabelText('At 1:32.25').tagName).toBe('BUTTON');
  expect(screen.queryByRole('img')).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Sort comments'), {
    target: { value: 'timestamp_ms' },
  });
  await waitFor(() =>
    expect(request).toHaveBeenCalledWith(
      'tracks_comments_list',
      expect.objectContaining({
        query: expect.objectContaining({ ordering: 'timestamp_ms' }),
      }),
    ),
  );
});
it('uses neutral missing-artist and description fallbacks and private owner read-only state', async () => {
  session.set({ access: 'test', refresh: 'test' });
  setup({
    ...track,
    artist_details: [],
    description: '',
    visibility: 'private',
  });
  await screen.findByText('Artist details unavailable');
  expect(screen.queryByRole('region', { name: 'Related music' })).toBeNull();
  expect(
    request.mock.calls.some(
      ([operation]) => operation === 'discovery_tracks_retrieve',
    ),
  ).toBe(false);
  expect(screen.getByText('No description added.')).toBeInTheDocument();
  expect(
    screen.getByRole('button', { name: 'Repost', exact: true }),
  ).toBeDisabled();
  expect(
    screen.queryByLabelText('Join the conversation'),
  ).not.toBeInTheDocument();
});
it('shows deliberate loading and retry without exposing stale private data on a 404', async () => {
  const cache = setup({
    ...track,
    title: 'Private secret',
    visibility: 'private',
  });
  await screen.findByRole('heading', { name: 'Private secret' });
  request.mockRejectedValue(
    new RequestFailure({ status: 404, message: 'Hidden backend detail' }),
  );
  await act(async () => {
    await cache.invalidateQueries({ queryKey: ['track-detail'] });
  });
  expect(
    await screen.findByRole('heading', { name: 'Track unavailable' }),
  ).toBeInTheDocument();
  expect(screen.queryByText('Private secret')).not.toBeInTheDocument();
  expect(screen.queryByText('Hidden backend detail')).not.toBeInTheDocument();
});
it('makes malformed IDs unavailable without requesting the API', () => {
  setup(track, '/track/bad');
  expect(
    screen.getByRole('heading', { name: 'Track unavailable' }),
  ).toBeInTheDocument();
  expect(request).not.toHaveBeenCalled();
});
it('retains failed comment draft and idempotency key then clears only after confirmed success', async () => {
  session.set({ access: 'test', refresh: 'test' });
  setup();
  await screen.findByLabelText('Join the conversation');
  const calls = [];
  request.mockImplementation(async (operation, options) => {
    if (operation === 'tracks_comments_create') {
      calls.push(options);
      if (calls.length === 1) throw new TypeError('Offline');
      return comment;
    }
    return operation === 'tracks_retrieve' ? track : empty;
  });
  fireEvent.change(screen.getByLabelText('Join the conversation'), {
    target: { value: ' Keep me ' },
  });
  fireEvent.change(screen.getByLabelText(/Timestamp/), {
    target: { value: '1:32.250' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Post comment' }));
  await screen.findByText(/Your comment wasn’t confirmed/);
  expect(screen.getByLabelText('Join the conversation')).toHaveValue(
    ' Keep me ',
  );
  fireEvent.click(screen.getByRole('button', { name: 'Post comment' }));
  await screen.findByText('Comment posted.');
  expect(calls[0].payload).toEqual({ body: 'Keep me', timestamp_ms: 92250 });
  expect(calls[0].idempotencyKey).toBe(calls[1].idempotencyKey);
  expect(screen.getByLabelText('Join the conversation')).toHaveValue('');
});
it('keeps the repost count and state unchanged when a mutation fails', async () => {
  session.set({ access: 'test', refresh: 'test' });
  setup();
  await screen.findByRole('heading', { name: 'Test title' });
  request.mockRejectedValue(new TypeError('Offline'));
  fireEvent.click(screen.getByRole('button', { name: 'Repost', exact: true }));
  await screen.findByText(/Repost wasn’t confirmed/);
  expect(
    screen.getByRole('button', { name: 'Repost', exact: true }),
  ).toHaveAttribute('aria-pressed', 'false');
  expect(screen.getByText('2 reposts')).toBeInTheDocument();
});
it('links track cards and track search results while preserving context', () => {
  render(
    <MemoryRouter initialEntries={['/search?q=night&type=track']}>
      <TrackCard track={track} />
      <SearchResult
        result={{ kind: 'track', entity_id: id, label: 'Result track' }}
      />
      <SearchResult
        result={{ kind: 'artist', entity_id: 'artist', label: 'composer' }}
      />
    </MemoryRouter>,
  );
  expect(screen.getByRole('link', { name: /Test title/ })).toHaveAttribute(
    'href',
    `/track/${id}`,
  );
  expect(screen.getByRole('link', { name: /Result track/ })).toHaveAttribute(
    'href',
    `/track/${id}`,
  );
  expect(screen.getByRole('link', { name: /composer/ })).toHaveAttribute(
    'href',
    '/profiles/composer',
  );
});
it('loading and transport error states have recovery controls', async () => {
  let reject;
  setup(
    new Promise((resolve, fail) => {
      reject = fail;
    }),
  );
  expect(screen.getByLabelText('Loading track detail')).toBeInTheDocument();
  await act(async () => {
    reject(new TypeError('Offline'));
  });
  expect(
    await screen.findByRole('heading', { name: 'Couldn’t load this track' }),
  ).toBeInTheDocument();
  request.mockImplementation(async (operation) =>
    operation === 'tracks_retrieve' ? track : empty,
  );
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(
    await screen.findByRole('heading', { name: 'Test title' }),
  ).toBeInTheDocument();
});

it('responds to a keyboard-sized VisualViewport change without a fixed composer', async () => {
  const viewport = new EventTarget();
  viewport.height = window.innerHeight;
  vi.stubGlobal('visualViewport', viewport);
  try {
    setup();
    await screen.findByRole('heading', { name: 'Test title' });
    await act(async () => {
      viewport.height = window.innerHeight - 350;
      viewport.dispatchEvent(new Event('resize'));
    });
    expect(document.querySelector('.track-detail')).toHaveClass(
      'track-keyboard',
    );
    await act(async () => {
      viewport.height = window.innerHeight;
      viewport.dispatchEvent(new Event('resize'));
    });
    expect(document.querySelector('.track-detail')).not.toHaveClass(
      'track-keyboard',
    );
  } finally {
    vi.unstubAllGlobals();
  }
});

it('honors rate-limit retry timing instead of immediately resubmitting', async () => {
  const cache = setup();
  await screen.findByRole('heading', { name: 'Test title' });
  request.mockRejectedValue(
    new RequestFailure({ status: 429, waitSeconds: 5, message: 'Limited' }),
  );
  await act(async () => {
    await cache.invalidateQueries({ queryKey: ['track-detail'] });
  });
  await screen.findByRole('heading', { name: 'A little breathing room' });
  expect(
    screen.getByRole('button', { name: /Try again in [45]s/ }),
  ).toBeDisabled();
});

it.each([false, true])(
  'keeps visible track metadata in the accessible link name (row=%s)',
  (row) => {
    render(
      <MemoryRouter>
        <TrackCard
          track={{ ...track, genre: 'ambient', duration: 125 }}
          row={row}
          index={0}
        />
      </MemoryRouter>,
    );
    expect(screen.getByRole('link')).toHaveAccessibleName(
      /Test title Artist Name · ambient · 2:05/,
    );
    expect(screen.getByRole('link')).toHaveTextContent(
      /Test title Artist Name · ambient · 2:05/,
    );
  },
);

it.each([
  ['/profiles/composer?section=credits', 'profile'],
  ['/library#liked-tracks', 'library'],
  [`/playlists/${id}`, 'playlist'],
  ['/search?q=ambient&kind=track', 'search'],
  ['//outside.example/path', 'discovery'],
])('resolves the track return link for %s', async (returnTo, label) => {
  setup(track, { pathname: `/track/${id}`, state: { returnTo } });
  expect(
    screen.getByRole('link', { name: `← Back to ${label}` }),
  ).toHaveAttribute('href', label === 'discovery' ? '/discover' : returnTo);
  await screen.findByRole('heading', { name: 'Test title' });
});
it('preserves a track discussion deep link when signing in', async () => {
  const url = `/track/${id}?comment=removed#discussion-heading`;
  setup(track, url);
  for (const name of ['Sign in', 'Sign in to repost']) {
    expect(
      await screen.findByRole('link', { name, exact: true }),
    ).toHaveAttribute(
      'href',
      `/auth/sign-in?returnTo=${encodeURIComponent(url)}`,
    );
  }
});
