import { describe, expect, it, vi, beforeEach } from 'vitest';
import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { createQueryCache } from '../../application/query';
import { session } from '../../authentication/session';
import { editItem, message } from './data';
import { PlaylistForm } from './PlaylistForm';
import Library from './Library';
import { Collaboration } from './Collaboration';
const request = vi.hoisted(() => vi.fn());
vi.mock('../../authentication/client', () => ({
  authClient: () => ({ request }),
}));
function renderPage(ui) {
  return render(
    <QueryClientProvider client={createQueryCache()}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}
beforeEach(() => {
  session.forget();
  session.set({ access: 'test', refresh: 'test' });
  request.mockReset();
});
describe('library contracts and forms', () => {
  it('sends DELETE JSON revision, invalidates related caches and never retries a conflict', async () => {
    const error = { status: 409 };
    request.mockRejectedValue(error);
    const cache = { invalidateQueries: vi.fn().mockResolvedValue(undefined) };
    await expect(
      editItem({
        cache,
        scope: session.scope(),
        playlist: { id: 'playlist', revision: 4 },
        operation: 'playlists_items_destroy',
        track: 'track',
      }),
    ).rejects.toBe(error);
    expect(request).toHaveBeenCalledExactlyOnceWith('playlists_items_destroy', {
      parameters: { id: 'playlist' },
      payload: { revision: 4, track: 'track' },
    });
    expect(cache.invalidateQueries).toHaveBeenCalledTimes(4);
    expect(cache.invalidateQueries).toHaveBeenCalledWith({
      queryKey: ['social', session.scope()],
    });
    expect(message(error)).toContain('Review it');
  });
  it('does not send writes from an expired account scope', async () => {
    const scope = session.scope();
    session.forget();
    await expect(editItem({ scope })).rejects.toThrow('Session changed');
    expect(request).not.toHaveBeenCalled();
  });
  it('shows library empty collections and offers creation', async () => {
    request.mockResolvedValue({ count: 0, next: null, results: [] });
    renderPage(<Library />);
    expect(await screen.findByText('No playlists yet')).toBeVisible();
    expect(await screen.findByText('No liked tracks yet')).toBeVisible();
    await userEvent.click(
      screen.getByRole('button', { name: 'Create playlist' }),
    );
    expect(
      screen.getByRole('dialog', { name: 'Create playlist' }),
    ).toBeVisible();
  });
  it('renders loading and recoverable collection errors', async () => {
    request.mockRejectedValue({ status: 503 });
    renderPage(<Library />);
    expect(screen.getByText('Loading Playlists')).toBeInTheDocument();
    expect(screen.getByText('Loading Recently Played')).toBeInTheDocument();
    expect(await screen.findByText('Couldn’t load playlists')).toBeVisible();
    expect(
      await screen.findByText('Couldn’t load recently played'),
    ).toBeVisible();
    expect(screen.getAllByRole('button', { name: 'Try again' })).toHaveLength(
      3,
    );
  });
  it('creates with verified fields and blocks a second pending submit', async () => {
    request.mockImplementation(() => new Promise(() => {}));
    renderPage(<PlaylistForm scope={session.scope()} dismiss={vi.fn()} />);
    await userEvent.type(screen.getByLabelText('Title'), 'Evening');
    await userEvent.click(
      screen.getByRole('button', { name: 'Create playlist', exact: true }),
    );
    expect(request).toHaveBeenCalledExactlyOnceWith('playlists_create', {
      parameters: {},
      payload: { title: 'Evening', description: '', visibility: 'private' },
    });
    expect(screen.getByRole('button', { name: 'Saving…' })).toBeDisabled();
  });
  it('patches only changed metadata and preserves description', async () => {
    request.mockImplementation(() => new Promise(() => {}));
    renderPage(
      <PlaylistForm
        playlist={{
          id: 'p',
          title: 'Before',
          description: 'Keep this',
          visibility: 'public',
        }}
        scope={session.scope()}
        dismiss={vi.fn()}
      />,
    );
    await userEvent.clear(screen.getByLabelText('Title'));
    await userEvent.type(screen.getByLabelText('Title'), 'After');
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));
    expect(request).toHaveBeenCalledExactlyOnceWith(
      'playlists_partial_update',
      { parameters: { id: 'p' }, payload: { title: 'After' } },
    );
  });
  it('asks before discarding unsaved input using Escape', async () => {
    const dismiss = vi.fn();
    renderPage(<PlaylistForm scope={session.scope()} dismiss={dismiss} />);
    await userEvent.type(screen.getByLabelText('Title'), 'Keep');
    screen
      .getByRole('dialog')
      .dispatchEvent(new Event('cancel', { bubbles: true, cancelable: true }));
    expect(
      await screen.findByText('Discard your unsaved changes?'),
    ).toBeVisible();
    expect(dismiss).not.toHaveBeenCalled();
  });
});

describe('playlist access management', () => {
  const playlist = {
    id: '11111111-1111-4111-8111-111111111111',
    owner: 'owner',
    title: 'Night mixes',
  };
  const member = {
    id: '22222222-2222-4222-8222-222222222222',
    username: 'listener',
  };
  const list = (results) => ({ count: results.length, next: null, results });
  async function open(members = []) {
    request.mockResolvedValue(list(members));
    renderPage(<Collaboration scope={session.scope()} playlist={playlist} />);
    await userEvent.click(
      await screen.findByRole('button', {
        name: members.length ? 'Manage collaboration' : 'Collaborate…',
      }),
    );
    return screen.findByLabelText('Username or account ID');
  }
  it('keeps the roster on failed revoke and suppresses a duplicate grant', async () => {
    const input = await open([member]);
    await userEvent.type(input, member.id);
    await userEvent.click(screen.getByRole('button', { name: 'Grant access' }));
    expect(
      await screen.findByText('This person already has access.'),
    ).toBeVisible();
    expect(
      request.mock.calls.filter(([op]) => op.endsWith('_update')),
    ).toHaveLength(0);
    request.mockRejectedValueOnce({ status: 403 });
    await userEvent.click(
      screen.getByRole('button', { name: 'Remove access for listener' }),
    );
    expect(await screen.findByRole('alert')).toHaveTextContent('permission');
    expect(screen.getByText('listener')).toBeVisible();
    expect(screen.queryByText('Editor access removed.')).toBeNull();
  });
  it('retains the input on failed grant and disables repeated pending submissions', async () => {
    const input = await open();
    await userEvent.type(input, member.id);
    let reject;
    request.mockImplementationOnce(
      () =>
        new Promise((_, fail) => {
          reject = fail;
        }),
    );
    const grant = screen.getByRole('button', { name: 'Grant access' });
    await userEvent.dblClick(grant);
    expect(grant).toBeDisabled();
    expect(
      request.mock.calls.filter(([op]) => op.endsWith('_update')),
    ).toHaveLength(1);
    reject({ status: 400 });
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'active account',
    );
    expect(input).toHaveValue(member.id);
  });
  it('stops a pending username lookup before writing under another account', async () => {
    const input = await open();
    await userEvent.type(input, 'listener');
    let finish;
    request.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Grant access' }));
    session.forget();
    session.set({ access: 'new', refresh: 'new' });
    finish(member);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Account changed',
    );
    expect(
      request.mock.calls.filter(([op]) => op.endsWith('_update')),
    ).toHaveLength(0);
  });
});

it('discards a late shared-library response when the account changes', async () => {
  let finish, signal;
  const scope = session.scope();
  const empty = { count: 0, next: null, results: [] };
  request.mockImplementation((operation, options) => {
    if (operation === 'me_playlists_shared_list' && scope === session.scope()) {
      signal = options.signal;
      return new Promise((resolve) => {
        finish = resolve;
      });
    }
    return Promise.resolve(empty);
  });
  renderPage(<Library />);
  await userEvent.click(screen.getByRole('tab', { name: 'Shared' }));
  expect(screen.getByText('Loading Shared playlists')).toBeInTheDocument();
  act(() => {
    session.forget();
    session.set({ access: 'next', refresh: 'next' });
  });
  expect(signal.aborted).toBe(true);
  await act(async () =>
    finish({
      count: 1,
      next: null,
      results: [{ id: 'previous', title: 'Previous private playlist' }],
    }),
  );
  expect(await screen.findByText('No shared playlists yet')).toBeVisible();
  expect(screen.queryByText('Previous private playlist')).toBeNull();
});
