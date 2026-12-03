import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { beforeEach, expect, it, vi } from 'vitest';
import { createQueryCache } from '../../application/query';
import { session } from '../../authentication/session';
import { PlaylistTrackPicker } from './PlaylistTrackPicker';
import { usePlaylist } from './data';

const { anonymous, request } = vi.hoisted(() => ({
  anonymous: vi.fn(),
  request: vi.fn(),
}));
vi.mock('../../authentication/client', () => ({
  authClient: () => ({ anonymous, request }),
}));

const id = '11111111-1111-4111-8111-111111111111';
const existing = { id: 'existing', title: 'Moonrise' };
const candidate = { id: 'candidate', title: 'Azure' };
const catalogPage = (results = [], next = null) => ({
  results,
  count: results.length,
  next,
});
const searchbox = () =>
  screen.getByRole('searchbox', { name: 'Search playable tracks' });
const writes = () =>
  request.mock.calls.filter(([op]) => op === 'playlists_items_create');

let playlist;
let submit;
beforeEach(() => {
  session.forget();
  session.set({ access: 'test', refresh: 'test' });
  playlist = { id, title: 'Night mixes', revision: 4, tracks: [existing.id] };
  submit = async ({ payload }) => {
    playlist = {
      ...playlist,
      revision: playlist.revision + 1,
      tracks: [...playlist.tracks, payload.track],
    };
    return { revision: playlist.revision };
  };
  anonymous.mockReset().mockResolvedValue(catalogPage([existing, candidate]));
  request
    .mockReset()
    .mockImplementation(async (op, options) =>
      op === 'playlists_retrieve' ? playlist : submit(options),
    );
});

function showPicker() {
  function Host() {
    const scope = session.scope();
    const detail = usePlaylist(id, scope);
    return (
      detail.data && (
        <PlaylistTrackPicker
          playlist={detail.data}
          scope={scope}
          visible
          dismiss={vi.fn()}
        />
      )
    );
  }
  render(
    <QueryClientProvider client={createQueryCache()}>
      <Host />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

it('pages the playable search, announces loading, and suppresses late results', async () => {
  let release;
  let oldSignal;
  anonymous.mockImplementation((operation, { query, signal }) => {
    if (query.q === 'slow') {
      oldSignal = signal;
      return new Promise((resolve) => {
        release = resolve;
      });
    }
    if (query.q === 'azure')
      return Promise.resolve(
        query.page === 1
          ? catalogPage(
              [{ entity_id: 'candidate', label: 'Azure' }],
              '/api/v1/search/?page=2',
            )
          : catalogPage([{ entity_id: 'second', label: 'Azure sky' }]),
      );
    return Promise.resolve(catalogPage());
  });
  const user = showPicker();
  await screen.findByText('No recent tracks yet');
  await user.type(searchbox(), 'slow');
  await waitFor(() => expect(oldSignal).toBeDefined());
  expect(screen.getAllByText('Loading Matching tracks').length).toBeGreaterThan(
    0,
  );
  await user.clear(searchbox());
  await user.type(searchbox(), ' Azure {Enter}');
  await screen.findByRole('button', { name: 'Add Azure', exact: true });
  expect(oldSignal.aborted).toBe(true);
  await act(async () =>
    release(catalogPage([{ entity_id: 'late', label: 'Late result' }])),
  );
  expect(screen.queryByText('Late result')).toBeNull();
  const more = screen.getByRole('button', {
    name: 'Load more matching tracks',
  });
  await user.click(more);
  await screen.findByRole('button', { name: 'Add Azure sky' });
  expect(more).not.toBeInTheDocument();
  expect(anonymous).toHaveBeenCalledWith(
    'search_list',
    expect.objectContaining({
      query: { q: 'azure', type: 'track', page_size: 12, page: 2 },
    }),
  );
  await user.clear(searchbox());
  await user.type(searchbox(), 'missing{Enter}');
  expect(await screen.findByText('No matching tracks yet')).toBeVisible();
});

it('marks members, appends one track and refreshes the membership', async () => {
  const user = showPicker();
  expect(await screen.findByText('Already added')).toBeVisible();
  expect(screen.queryByRole('button', { name: 'Add Moonrise' })).toBeNull();
  await user.click(screen.getByRole('button', { name: 'Add Azure' }));
  expect(
    await screen.findByText('Added Azure to this playlist.'),
  ).toBeVisible();
  expect(screen.getAllByText('Already added')).toHaveLength(2);
  expect(writes()).toEqual([
    [
      'playlists_items_create',
      { parameters: { id }, payload: { revision: 4, track: candidate.id } },
    ],
  ]);
});

it('refreshes after a conflict and retries only after a deliberate second press', async () => {
  const append = submit;
  submit = async (options) => {
    if (options.payload.revision === 4) {
      playlist = { ...playlist, revision: 5 };
      throw { status: 409 };
    }
    return append(options);
  };
  const user = showPicker();
  const add = await screen.findByRole('button', { name: 'Add Azure' });
  await user.click(add);
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'playlist changed while the picker was open',
  );
  expect(writes()).toHaveLength(1);
  await user.click(add);
  expect(
    await screen.findByText('Added Azure to this playlist.'),
  ).toBeVisible();
  expect(writes().map(([, options]) => options.payload.revision)).toEqual([
    4, 5,
  ]);
});

it.each([
  [
    { track: ['Duplicate playlist track'] },
    'That track is already in this playlist.',
  ],
  [
    { tracks: ['One or more tracks are unavailable'] },
    'That track is no longer available to add.',
  ],
])(
  'distinguishes a catalog or membership rejection from a revision conflict',
  async (details, feedback) => {
    submit = async () => {
      throw { status: 400, details };
    };
    const user = showPicker();
    await user.click(await screen.findByRole('button', { name: 'Add Azure' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(feedback);
    expect(writes()).toHaveLength(1);
  },
);
