import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, expect, it, vi } from 'vitest';
import { createQueryCache } from '../../application/query';
import { session } from '../../authentication/session';
import PlaylistDetail from './PlaylistDetail';
import { libraryCollectionKey, playlistKey } from './data';

const request = vi.hoisted(() => vi.fn());
vi.mock('../../authentication/client', () => ({
  authClient: () => ({ request }),
}));

const playlistId = '11111111-1111-4111-8111-111111111111';
const tracks = ['Moonrise', 'Azure', 'Dawn'].map((title, i) => ({
  id: `22222222-2222-4222-8222-22222222222${i}`,
  title,
  visibility: 'private',
  status: 'draft',
}));
const [moonrise, azure, dawn] = tracks;
const move = 'playlists_items_partial_update';
const remove = 'playlists_items_destroy';
const writes = () =>
  request.mock.calls.filter(([operation]) =>
    [move, remove].includes(operation),
  );
const control = (name) => screen.getByRole('button', { name, exact: true });
const titles = () =>
  within(
    within(screen.getByRole('region', { name: 'Tracks' })).getByRole('list'),
  )
    .getAllByRole('heading', { level: 3 })
    .map((heading) => heading.textContent);

let playlist;
let submit;
let listedTracks;
beforeEach(() => {
  session.forget();
  session.set({ access: 'test', refresh: 'test' });
  playlist = {
    id: playlistId,
    owner: 'owner',
    title: 'Night mixes',
    revision: 4,
    visibility: 'private',
    can_edit_items: true,
    tracks: tracks.map((track) => track.id),
  };
  listedTracks = () => playlist.tracks;
  submit = async (operation, payload) => {
    applyEdit(operation, payload);
    return { revision: playlist.revision };
  };
  request.mockReset().mockImplementation(async (operation, options) => {
    if (operation === 'playlists_retrieve') return playlist;
    if (operation === 'playlists_items_list') {
      const ids = await listedTracks(options.signal);
      const results = ids.map((id, position) => ({
        id: `entry-${id}`,
        track: id,
        position,
        title: tracks.find((track) => track.id === id).title,
      }));
      return { results, next: null, count: results.length };
    }
    if (operation === 'tracks_retrieve')
      return tracks.find((track) => track.id === options.parameters.id);
    if ([move, remove].includes(operation))
      return submit(operation, options.payload);
    return { id: 'editor', username: 'editor' };
  });
});

function applyEdit(operation, { revision, track, position }) {
  expect(revision).toBe(playlist.revision);
  const updated = playlist.tracks.filter((id) => id !== track);
  if (operation === move) updated.splice(position, 0, track);
  playlist = { ...playlist, revision: revision + 1, tracks: updated };
}

async function open(cache = createQueryCache()) {
  render(
    <QueryClientProvider client={cache}>
      <MemoryRouter initialEntries={[`/playlists/${playlistId}`]}>
        <Routes>
          <Route path="/playlists/:playlistId" element={<PlaylistDetail />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await screen.findByRole('heading', { name: 'Dawn' });
  return userEvent.setup();
}

it.each([
  ['Moonrise', 'down', moonrise.id, 1, ['Azure', 'Moonrise', 'Dawn']],
  ['Azure', 'up', azure.id, 0, ['Azure', 'Moonrise', 'Dawn']],
  ['Azure', 'down', azure.id, 2, ['Moonrise', 'Dawn', 'Azure']],
  ['Dawn', 'up', dawn.id, 1, ['Moonrise', 'Dawn', 'Azure']],
])(
  'moves %s %s using the visible revision and position',
  async (title, direction, id, position, order) => {
    const user = await open();
    expect(control('Move Moonrise up')).toHaveAttribute(
      'aria-disabled',
      'true',
    );
    expect(control('Move Dawn down')).toHaveAttribute('aria-disabled', 'true');
    await user.click(control('Move Moonrise up'));
    await user.click(control('Move Dawn down'));
    expect(writes()).toHaveLength(0);
    await user.click(control(`Move ${title} ${direction}`));
    expect(
      await screen.findByText(`${title} moved to position ${position + 1}.`),
    ).toBeVisible();
    expect(titles()).toEqual(order);
    expect(writes()).toEqual([
      [
        move,
        {
          parameters: { id: playlistId },
          payload: { revision: 4, track: id, position },
        },
      ],
    ]);
  },
);

async function pollDetail(cache) {
  await act(() =>
    cache.refetchQueries({
      queryKey: playlistKey(session.scope(), playlistId),
      exact: true,
    }),
  );
}

function reorderElsewhere() {
  playlist = {
    ...playlist,
    revision: 5,
    tracks: [dawn.id, moonrise.id, azure.id],
  };
}

it('blocks moves from old visible rows until a detail poll and row refresh agree', async () => {
  const cache = createQueryCache();
  const user = await open(cache);
  let deliver;
  listedTracks = () =>
    new Promise((resolve) => {
      deliver = resolve;
    });
  reorderElsewhere();
  await pollDetail(cache);

  expect(
    await screen.findByText(
      'Playlist order changed elsewhere. Refreshing tracks…',
    ),
  ).toBeVisible();
  expect(titles()).toEqual(['Moonrise', 'Azure', 'Dawn']);
  expect(control('Move Moonrise up')).toHaveAttribute('aria-disabled', 'true');
  expect(control('Move Moonrise down')).toHaveAttribute(
    'aria-disabled',
    'true',
  );
  expect(control('Add tracks')).toBeEnabled();
  await user.click(control('Move Moonrise down'));
  expect(writes()).toHaveLength(0);

  listedTracks = () => playlist.tracks;
  await act(() => deliver(playlist.tracks));
  await waitFor(() => expect(titles()).toEqual(['Dawn', 'Moonrise', 'Azure']));
  expect(control('Move Dawn up')).toHaveAttribute('aria-disabled', 'true');
  expect(control('Move Moonrise down')).not.toHaveAttribute('aria-disabled');
  expect(writes()).toHaveLength(0);
  await user.click(control('Move Moonrise down'));
  expect(
    await screen.findByText('Moonrise moved to position 3.'),
  ).toBeVisible();
  expect(titles()).toEqual(['Dawn', 'Azure', 'Moonrise']);
  expect(writes().map(([, { payload }]) => payload)).toEqual([
    { revision: 5, track: moonrise.id, position: 2 },
  ]);
});

it('preserves old rows and disables moves when synchronization fails, then allows a retry', async () => {
  const cache = createQueryCache();
  const user = await open(cache);
  listedTracks = () => Promise.reject(new Error('offline'));
  reorderElsewhere();
  await pollDetail(cache);

  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Couldn’t load tracks',
  );
  expect(titles()).toEqual(['Moonrise', 'Azure', 'Dawn']);
  expect(control('Move Moonrise down')).toHaveAttribute(
    'aria-disabled',
    'true',
  );
  await user.click(control('Move Moonrise down'));
  expect(writes()).toHaveLength(0);
  expect(control('Add tracks')).toBeEnabled();
  expect(control('Remove Moonrise from playlist')).not.toHaveAttribute(
    'aria-disabled',
  );

  listedTracks = () => playlist.tracks;
  await user.click(control('Try again'));
  await waitFor(() => expect(titles()).toEqual(['Dawn', 'Moonrise', 'Azure']));
  expect(control('Move Moonrise down')).not.toHaveAttribute('aria-disabled');
  expect(writes()).toHaveLength(0);
});

it('ignores a replaced row request and an older detail response after accepting a newer order', async () => {
  const cache = createQueryCache();
  const user = await open(cache);
  const old = playlist;
  let deliverOld;
  let oldSignal;
  listedTracks = (signal) => {
    oldSignal = signal;
    return new Promise((resolve) => {
      deliverOld = resolve;
    });
  };
  let oldRead;
  await act(() => {
    oldRead = cache.refetchQueries({
      queryKey: libraryCollectionKey(
        session.scope(),
        'playlists_items_list',
        playlistId,
      ),
      exact: true,
    });
  });
  await waitFor(() => expect(oldSignal).toBeDefined());
  reorderElsewhere();
  const latest = playlist;
  listedTracks = () => latest.tracks;
  await pollDetail(cache);
  await waitFor(() => expect(titles()).toEqual(['Dawn', 'Moonrise', 'Azure']));
  expect(oldSignal.aborted).toBe(true);
  await act(async () => {
    deliverOld(old.tracks);
    await oldRead;
  });

  playlist = old;
  await pollDetail(cache);
  playlist = latest;
  listedTracks = () => playlist.tracks;
  expect(titles()).toEqual(['Dawn', 'Moonrise', 'Azure']);
  expect(control('Move Dawn up')).toHaveAttribute('aria-disabled', 'true');
  await user.click(control('Move Moonrise down'));
  expect(
    await screen.findByText('Moonrise moved to position 3.'),
  ).toBeVisible();
  expect(writes().map(([, { payload }]) => payload)).toEqual([
    { revision: 5, track: moonrise.id, position: 2 },
  ]);
});

it.each([
  ['Moonrise', ['Azure', 'Dawn']],
  ['Dawn', ['Moonrise', 'Azure']],
])(
  'confirms removal of %s and keeps the other rows in order',
  async (title, order) => {
    const user = await open();
    const trigger = control(`Remove ${title} from playlist`);
    await user.click(trigger);
    expect(screen.getByRole('dialog')).toHaveTextContent(
      'The track stays in the catalog.',
    );
    await user.click(control('Cancel'));
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(trigger).toHaveFocus();
    expect(writes()).toHaveLength(0);
    await user.click(trigger);
    await user.click(control('Remove track'));
    expect(
      await screen.findByText(`${title} removed from playlist.`),
    ).toBeVisible();
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(titles()).toEqual(order);
    expect(screen.getByRole('heading', { name: 'Tracks' })).toHaveFocus();
    expect(writes()).toHaveLength(1);
  },
);

it('keeps management controls hidden for a read-only viewer', async () => {
  playlist.can_edit_items = false;
  await open();
  expect(
    screen.queryByRole('button', {
      name: /^(Move .* (up|down)|Remove .* from playlist|Add tracks)$/,
    }),
  ).toBeNull();
});

it('refreshes after a conflict and writes again only after a new action', async () => {
  const apply = submit;
  submit = async (operation, payload) => {
    if (payload.revision === 4) {
      playlist = {
        ...playlist,
        revision: 5,
        tracks: [azure.id, moonrise.id, dawn.id],
      };
      throw { status: 409 };
    }
    return apply(operation, payload);
  };
  const user = await open();
  await user.click(control('Move Dawn up'));
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'This playlist changed elsewhere',
  );
  expect(titles()).toEqual(['Azure', 'Moonrise', 'Dawn']);
  expect(writes()).toHaveLength(1);
  await user.click(control('Move Dawn up'));
  expect(await screen.findByText('Dawn moved to position 2.')).toBeVisible();
  expect(titles()).toEqual(['Azure', 'Dawn', 'Moonrise']);
  expect(writes().map(([, options]) => options.payload.revision)).toEqual([
    4, 5,
  ]);
});

it('blocks repeat edits during a pending move and preserves the list on failure', async () => {
  let reject;
  submit = () =>
    new Promise((_, fail) => {
      reject = fail;
    });
  const user = await open();
  await user.dblClick(control('Move Moonrise down'));
  expect(control('Move Azure down')).toHaveAttribute('aria-disabled', 'true');
  expect(control('Add tracks')).toBeDisabled();
  await user.click(control('Move Azure down'));
  expect(writes()).toHaveLength(1);
  await act(async () => reject(new Error('offline')));
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'The change was not confirmed',
  );
  expect(titles()).toEqual(['Moonrise', 'Azure', 'Dawn']);
});

it('shows unavailable and permission failures in the confirmation dialog without removing anything', async () => {
  const user = await open();
  await user.click(control('Remove Azure from playlist'));
  submit = async () => {
    throw {
      status: 400,
      details: { tracks: ['One or more tracks are unavailable'] },
    };
  };
  await user.click(control('Remove track'));
  expect(
    await within(screen.getByRole('dialog')).findByRole('alert'),
  ).toHaveTextContent('no longer available');
  submit = async () => {
    throw { status: 403 };
  };
  await user.click(control('Remove track'));
  expect(
    await within(screen.getByRole('dialog')).findByText(
      'You do not have permission to change this playlist.',
    ),
  ).toBeVisible();
  expect(titles()).toEqual(['Moonrise', 'Azure', 'Dawn']);
});
