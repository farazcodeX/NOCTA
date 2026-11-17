import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { createQueryCache } from '../../application/query';
import { session } from '../../authentication/session';
import { editItem, message } from './data';
import { PlaylistForm } from './PlaylistForm';
import Library from './Library';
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
    expect(await screen.findByText('Couldn’t load playlists')).toBeVisible();
    expect(screen.getAllByRole('button', { name: 'Try again' })).toHaveLength(
      2,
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
