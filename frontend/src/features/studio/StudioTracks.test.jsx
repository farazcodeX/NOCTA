import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { createMemoryRouter, Outlet, RouterProvider } from 'react-router-dom';
import { beforeEach, expect, it, vi } from 'vitest';
import { authClient } from '../../authentication/client';
import { StudioTracks } from './Studio';

vi.mock('../../authentication/client', () => ({ authClient: vi.fn() }));

const request = vi.fn();
const track = (id, title) => ({
  id,
  title,
  status: 'draft',
  visibility: 'private',
  updated_at: '2026-01-01T00:00:00Z',
});
function page(results = [], nextPage) {
  return {
    results,
    count: results.length,
    next: nextPage
      ? `${window.location.origin}/api/v1/me/tracks/?page=${nextPage}`
      : null,
  };
}

function setup(search = '', overview = false) {
  const router = createMemoryRouter(
    [
      {
        element: (
          <Outlet
            context={{ viewer: { scope: 4 }, account: {}, canCreate: true }}
          />
        ),
        children: [
          {
            path: '/studio/tracks',
            element: <StudioTracks overview={overview} />,
          },
          { path: '/studio/tracks/:id', element: <h1>Editor</h1> },
        ],
      },
    ],
    { initialEntries: [`/studio/tracks${search}`] },
  );
  const cache = new QueryClient();
  render(
    <QueryClientProvider client={cache}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { router, user: userEvent.setup() };
}
const search = () =>
  screen.getByRole('searchbox', { name: 'Search your tracks' });
const trackRequests = () =>
  request.mock.calls
    .filter(([operation]) => operation === 'me_tracks_list')
    .map(([, options]) => options.query);

beforeEach(() => {
  request.mockReset().mockResolvedValue(page());
  authClient.mockReturnValue({ request });
});

it('uses default ordering for unsupported sort input and bounds search before requesting', async () => {
  setup(`?sort=surprise&q=${'x'.repeat(220)}`);
  expect(screen.getByLabelText('Sort by')).toHaveDisplayValue('Newest first');
  expect(search()).toHaveAttribute('maxlength', '200');
  expect(search()).toHaveValue('x'.repeat(200));
  await waitFor(() =>
    expect(trackRequests()).toEqual([
      { search: 'x'.repeat(200), page: 1, page_size: 12 },
    ]),
  );
});

it('debounces typing, submits Enter immediately and discards a late result', async () => {
  let finishOld;
  request.mockImplementation((operation, { query }) =>
    query?.search === 'night'
      ? new Promise((resolve) => (finishOld = resolve))
      : Promise.resolve(
          page(query?.search ? [track('new', 'New result')] : []),
        ),
  );
  const { user, router } = setup();
  await user.type(search(), 'night');
  expect(trackRequests()).toEqual([{ page: 1, page_size: 12 }]);
  await waitFor(() => expect(finishOld).toBeTypeOf('function'));
  expect(router.state.location.search).toBe('?q=night');
  const staleSignal = request.mock.calls.at(-1)[1].signal;
  await user.clear(search());
  await user.type(search(), 'dawn{Enter}');
  expect(router.state.location.search).toBe('?q=dawn');
  expect(
    await screen.findByRole('link', { name: 'New result', exact: true }),
  ).toBeVisible();
  expect(staleSignal.aborted).toBe(true);
  await act(async () => finishOld(page([track('old', 'Late result')])));
  expect(
    screen.queryByRole('link', { name: 'Late result', exact: true }),
  ).not.toBeInTheDocument();
  expect(
    trackRequests().filter(({ search }) => search === 'dawn'),
  ).toHaveLength(1);
});

it('combines criteria, deduplicates pages, and restarts when switching criteria', async () => {
  request.mockImplementation((operation, { query }) =>
    Promise.resolve(
      query.page === 2
        ? page([track('a', 'First track'), track('b', 'Second track')])
        : page([track('a', 'First track')], 2),
    ),
  );
  const { router, user } = setup('?q=night&status=draft&audio=ready');
  expect(
    await screen.findByRole('link', { name: 'First track', exact: true }),
  ).toBeVisible();
  await user.click(
    screen.getByRole('button', { name: 'Load more studio tracks' }),
  );
  expect(
    await screen.findByRole('link', { name: 'Second track', exact: true }),
  ).toBeVisible();
  expect(
    screen.getAllByRole('link', { name: 'First track', exact: true }),
  ).toHaveLength(1);
  await user.selectOptions(screen.getByLabelText('Sort by'), 'oldest');
  expect(router.state.location.search).toBe(
    '?q=night&status=draft&audio=ready&sort=oldest',
  );
  await waitFor(() =>
    expect(trackRequests().at(-1)).toEqual({
      search: 'night',
      status: 'draft',
      audio_state: 'ready',
      ordering: 'created_at',
      page: 1,
      page_size: 12,
    }),
  );
  expect(
    screen.queryByRole('link', { name: 'Second track', exact: true }),
  ).not.toBeInTheDocument();
  await user.selectOptions(screen.getByLabelText('Publication'), 'published');
  expect(trackRequests().at(-1)).toMatchObject({
    status: 'published',
    page: 1,
  });
  await user.selectOptions(screen.getByLabelText('Publication'), 'draft');
  expect(
    await screen.findByRole('link', { name: 'First track', exact: true }),
  ).toBeVisible();
  await user.selectOptions(screen.getByLabelText('Sort by'), '');
  expect(
    screen.queryByRole('link', { name: 'Second track', exact: true }),
  ).not.toBeInTheDocument();
  await user.click(
    screen.getByRole('link', { name: /^Manage\s*First track$/ }),
  );
  expect(router.state.location.state).toEqual({
    returnTo: '/studio/tracks?q=night&status=draft&audio=ready',
  });
});

it('keeps new filters in a separate collection while a previous page is pending', async () => {
  let finishPage;
  request.mockImplementation((operation, { query }) => {
    if (query.page === 2)
      return new Promise((resolve) => (finishPage = resolve));
    return Promise.resolve(
      query.audio_state
        ? page([track('ready', 'Ready track')])
        : page([track('draft', 'Draft track')], 2),
    );
  });
  const { user } = setup('?status=draft');
  const more = await screen.findByRole('button', {
    name: 'Load more studio tracks',
  });
  await user.click(more);
  await waitFor(() => expect(finishPage).toBeTypeOf('function'));
  await user.selectOptions(screen.getByLabelText('Active audio'), 'ready');
  expect(
    await screen.findByRole('link', { name: 'Ready track', exact: true }),
  ).toBeVisible();
  await act(async () =>
    finishPage(page([track('stale', 'Stale second page')])),
  );
  expect(
    screen.queryByRole('link', { name: 'Stale second page', exact: true }),
  ).not.toBeInTheDocument();
  expect(trackRequests().at(-1)).toMatchObject({
    status: 'draft',
    audio_state: 'ready',
    page: 1,
  });
});

it('shows criteria-specific empty states and clears the controls', async () => {
  const { router, user } = setup('?q=missing');
  expect(
    await screen.findByText('Try a different title or description.'),
  ).toBeVisible();
  await user.selectOptions(screen.getByLabelText('Active audio'), 'failed');
  expect(
    await screen.findByText(
      'Try another search or adjust the publication and audio filters.',
    ),
  ).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Clear search' }));
  expect(search()).toHaveFocus();
  expect(
    await screen.findByText('Try a different publication or audio filter.'),
  ).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Clear filters' }));
  expect(router.state.location.search).toBe('');
  expect(await screen.findByText(/Start by creating a track/)).toBeVisible();
});

it('keeps Overview unfiltered and keeps its upload link', async () => {
  setup('?q=ignored&sort=oldest&status=draft&audio=ready', true);
  expect(screen.queryByRole('searchbox')).not.toBeInTheDocument();
  expect(
    screen.getByRole('link', { name: 'Upload a track', exact: true }),
  ).toHaveAttribute('href', '/studio/new');
  await waitFor(() =>
    expect(trackRequests()).toContainEqual({ page: 1, page_size: 12 }),
  );
});
