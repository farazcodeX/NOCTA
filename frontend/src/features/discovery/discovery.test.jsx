import { useEffect } from 'react';
import {
  render,
  screen,
  fireEvent,
  waitFor,
  act,
} from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import {
  QueryClient,
  QueryClientProvider,
  useQueryClient,
} from '@tanstack/react-query';
import { it, expect, vi, afterEach } from 'vitest';
import { Environment } from '../../application/Environment';
import { session } from '../../authentication/session';
import { Cover } from '../../components/Media';
import { TrackCard, ArtistCard, SearchResult } from './Collection';
import Search from './Search';
import { nextPage, uniqueResults, searchState, queryProblem } from './data';
vi.mock('../../authentication/client', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    authClient: () =>
      actual.makeAuthClient({
        origin: window.location.origin,
        send: (...args) => fetch(...args),
      }),
  };
});
const json = (data) =>
  new Response(JSON.stringify(data), {
    headers: { 'content-type': 'application/json' },
  });
const empty = { count: 0, next: null, previous: null, results: [] };
function Location() {
  const location = useLocation();
  return <output aria-label="Current URL">{location.search}</output>;
}
function renderSearch(url = '/search') {
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter initialEntries={[url]}>
        <Search />
        <Location />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
afterEach(() => {
  vi.useRealTimers();
  session.forget();
});
it('normalizes URL types and rejects invalid query lengths', () => {
  expect(
    searchState(
      new URLSearchParams('q=night&type=artist&ordering=popular&genre=jazz'),
    ),
  ).toEqual({ q: 'night', type: 'artist', ordering: 'relevance' });
  expect(queryProblem('a')).toContain('2 characters');
  expect(queryProblem('night')).toBeNull();
});
it('deduplicates paginated results in server order while preserving entity kinds', () => {
  expect(
    uniqueResults([
      { results: [{ id: 'a' }, { id: 'b' }] },
      { results: [{ id: 'b' }, { id: 'c' }] },
    ]),
  ).toEqual([{ id: 'a' }, { id: 'b' }, { id: 'c' }]);
  expect(
    uniqueResults([
      {
        results: [
          { entity_id: 'a', kind: 'track' },
          { entity_id: 'a', kind: 'profile' },
        ],
      },
    ]),
  ).toHaveLength(2);
});
it('only accepts pagination for the expected endpoint and trusted origin', () => {
  expect(
    nextPage(
      { next: '/api/v1/search/?page=2' },
      'search_list',
      'https://api.test',
    ),
  ).toBe(2);
  expect(() =>
    nextPage(
      { next: 'https://evil.test/api/v1/search/?page=2' },
      'search_list',
      'https://api.test',
    ),
  ).toThrow();
  expect(() =>
    nextPage({ next: '/api/v1/me/?page=2' }, 'search_list', 'https://api.test'),
  ).toThrow();
});
it('renders server metadata without inventing play statistics or playback', () => {
  render(
    <MemoryRouter>
      <TrackCard
        track={{
          id: 'a',
          title: 'Long track title',
          genre: 'ambient',
          duration: 62,
          artists: ['artist'],
          artist_details: [
            { id: 'artist', name: 'composer', avatar_url: null },
          ],
        }}
      />
      <ArtistCard artist={{ id: 'artist', username: 'composer' }} />
      <SearchResult
        result={{
          kind: 'playlist',
          label: 'Night collection',
          summary: 'Quiet music',
        }}
      />
    </MemoryRouter>,
  );
  expect(screen.getByText('Long track title')).toBeVisible();
  expect(screen.getByText('composer · ambient · 1:02')).toBeVisible();
  expect(
    screen.queryByRole('button', { name: /play/i }),
  ).not.toBeInTheDocument();
});
it('falls back cleanly when artwork fails', () => {
  const { container } = render(
    <Cover url="/missing.png" description="Artwork" />,
  );
  fireEvent.error(screen.getByAltText('Artwork'));
  expect(container.querySelector('img')).toBeNull();
});
it('debounces typing and synchronizes shareable URL state', async () => {
  const send = vi
    .spyOn(globalThis, 'fetch')
    .mockImplementation(async () => json(empty));
  renderSearch();
  vi.useFakeTimers();
  fireEvent.change(screen.getByRole('searchbox', { name: 'Search catalog' }), {
    target: { value: 'night' },
  });
  await act(async () => {
    await vi.advanceTimersByTimeAsync(299);
  });
  expect(send).not.toHaveBeenCalled();
  await act(async () => {
    await vi.advanceTimersByTimeAsync(1);
  });
  vi.useRealTimers();
  await waitFor(() => expect(send).toHaveBeenCalledTimes(1));
  expect(screen.getByLabelText('Current URL')).toHaveTextContent('q=night');
  expect(send.mock.calls[0][1].credentials).toBe('omit');
  expect(send.mock.calls[0][1].headers.has('Authorization')).toBe(false);
});
it('restores categories, sorting and filters from a URL', async () => {
  const send = vi
    .spyOn(globalThis, 'fetch')
    .mockImplementation(async () => json(empty));
  renderSearch('/search?q=night&type=track&ordering=popular&genre=ambient');
  await waitFor(() => expect(send).toHaveBeenCalled());
  const url = send.mock.calls.find(([url]) =>
    url.pathname.endsWith('/search/'),
  )[0];
  expect(url.searchParams.get('genre')).toBe('ambient');
  expect(url.searchParams.get('ordering')).toBe('popular');
  fireEvent.click(screen.getByRole('button', { name: 'Artists' }));
  await waitFor(() =>
    expect(screen.getByLabelText('Current URL')).toHaveTextContent(
      'type=artist',
    ),
  );
  expect(screen.queryByLabelText('Sort results')).not.toBeInTheDocument();
});
it('cancels obsolete searches so late results cannot overwrite a new query', async () => {
  let release;
  let signal;
  vi.spyOn(globalThis, 'fetch').mockImplementation((url, options) => {
    if (url.searchParams.get('q') === 'old') {
      signal = options.signal;
      return new Promise((resolve) => {
        release = resolve;
      });
    }
    return Promise.resolve(
      json({
        ...empty,
        count: 1,
        results: [
          { entity_id: 'new', kind: 'track', label: 'New result', summary: '' },
        ],
      }),
    );
  });
  renderSearch('/search?q=old');
  await waitFor(() => expect(release).toBeDefined());
  fireEvent.change(screen.getByRole('searchbox', { name: 'Search catalog' }), {
    target: { value: 'new' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Search', exact: true }));
  expect(await screen.findByText('New result')).toBeVisible();
  expect(signal.aborted).toBe(true);
  await act(async () =>
    release(
      json({
        ...empty,
        count: 1,
        results: [{ entity_id: 'old', kind: 'track', label: 'Old result' }],
      }),
    ),
  );
  expect(screen.queryByText('Old result')).not.toBeInTheDocument();
});
it('shows failures, retries, then renders an empty state', async () => {
  let requests = 0;
  vi.spyOn(globalThis, 'fetch').mockImplementation(async () =>
    ++requests === 1
      ? new Response('unavailable', { status: 503 })
      : json(empty),
  );
  renderSearch('/search?q=night');
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Couldn’t load results',
  );
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(await screen.findByText('No results yet')).toBeVisible();
});
it('clears cached responses on login and logout', () => {
  let cache;
  function Capture() {
    const client = useQueryClient();
    useEffect(() => {
      cache = client;
    }, [client]);
    return null;
  }
  render(
    <Environment>
      <Capture />
    </Environment>,
  );
  cache.setQueryData(['discovery', 'fixture'], { secret: 'first account' });
  act(() => session.set({ access: 'one', refresh: 'one' }));
  expect(cache.getQueryData(['discovery', 'fixture'])).toBeUndefined();
  cache.setQueryData(['discovery', 'fixture'], { secret: 'first account' });
  act(() => session.forget());
  expect(cache.getQueryData(['discovery', 'fixture'])).toBeUndefined();
});

it('does not display credit UUIDs when identity metadata is absent and uses actual search images', () => {
  const { container } = render(
    <MemoryRouter>
      <TrackCard
        track={{
          title: 'No credit',
          artists: ['private-id'],
          artist_details: [],
        }}
      />
      <SearchResult
        result={{
          kind: 'track',
          entity_id: 'a',
          label: 'With artwork',
          summary: '',
          image_url: '/api/v1/tracks/a/artwork/',
        }}
      />
    </MemoryRouter>,
  );
  expect(screen.queryByText('private-id')).not.toBeInTheDocument();
  expect(container.querySelector('img').src).toBe(
    new URL('/api/v1/tracks/a/artwork/', window.location.origin).href,
  );
});
