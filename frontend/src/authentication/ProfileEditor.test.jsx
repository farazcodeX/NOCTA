import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {
  QueryClient,
  QueryClientProvider,
  useQueryClient,
} from '@tanstack/react-query';
import { createMemoryRouter, Link, RouterProvider } from 'react-router-dom';
import { useRef, useSyncExternalStore } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ProfileEditor } from './ProfileEditor';
import { authClient } from './client';
import { session } from './session';

vi.mock('./client', () => ({ authClient: vi.fn() }));

const first = {
  id: 'artist-one',
  username: 'nightwave',
  first_name: 'Night',
  last_name: 'Wave',
  biography: 'Music after dark.',
  private: false,
};
const second = {
  id: 'artist-two',
  username: 'daywave',
  first_name: 'Day',
  last_name: 'Wave',
  biography: 'Music at dawn.',
  private: true,
};

let request;
let makeUrl;
let releaseUrl;
function Account({ profile }) {
  const scope = useSyncExternalStore(session.listen, session.scope);
  const dirtyRef = useRef(false);
  return (
    <>
      <ProfileEditor
        key={scope}
        scope={scope}
        profile={profile()}
        dirtyRef={dirtyRef}
      />
      <Link to="/another">Another page</Link>
    </>
  );
}

function setup(profile = () => first) {
  function Route() {
    const cache = useQueryClient();
    return (
      <Account profile={() => cache.getQueryData(['account']) ?? profile()} />
    );
  }
  const cache = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const router = createMemoryRouter([
    { path: '/', element: <Route /> },
    { path: '/another', element: <h1>Another page</h1> },
  ]);
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={cache}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { user, cache };
}

async function open(user) {
  await user.click(screen.getByRole('button', { name: 'Edit artist profile' }));
}

beforeEach(() => {
  session.set({ access: 'first', refresh: 'first-refresh' });
  request = vi.fn();
  authClient.mockReturnValue({ request });
  let sequence = 0;
  makeUrl = vi.fn(() => `blob:avatar-${++sequence}`);
  releaseUrl = vi.fn();
  vi.stubGlobal(
    'URL',
    class extends URL {
      static createObjectURL = makeUrl;
      static revokeObjectURL = releaseUrl;
    },
  );
});

afterEach(() => {
  act(() => session.forget());
  vi.unstubAllGlobals();
});

describe('artist profile editor', () => {
  it('prefills the form, sends only changed values and prevents duplicate saves', async () => {
    let finish;
    request.mockImplementation(
      () => new Promise((resolve) => (finish = resolve)),
    );
    const { user, cache } = setup();
    await open(user);
    expect(screen.getByLabelText('First name')).toHaveValue('Night');
    expect(screen.getByLabelText('Last name')).toHaveValue('Wave');
    expect(screen.getByLabelText('Bio')).toHaveValue('Music after dark.');
    expect(screen.getByLabelText('Profile visibility')).toHaveValue('public');
    expect(screen.getByRole('button', { name: 'Save profile' })).toBeDisabled();
    await user.clear(screen.getByLabelText('First name'));
    await user.type(screen.getByLabelText('First name'), 'Nocturne');
    await user.selectOptions(
      screen.getByLabelText('Profile visibility'),
      'private',
    );
    const save = screen.getByRole('button', { name: 'Save profile' });
    fireEvent.submit(save.form);
    fireEvent.submit(save.form);
    expect(request).toHaveBeenCalledTimes(1);
    expect(request).toHaveBeenCalledWith(
      'me_partial_update',
      expect.objectContaining({
        payload: { first_name: 'Nocturne', private: true },
      }),
    );
    expect(screen.getByRole('button', { name: 'Saving…' })).toBeDisabled();
    await act(async () =>
      finish({ ...first, first_name: 'Nocturne', private: true }),
    );
    expect(screen.getByRole('status')).toHaveTextContent('Profile saved.');
    expect(cache.getQueryData(['account'])).toMatchObject({
      first_name: 'Nocturne',
      private: true,
    });
  });

  it('retains the draft after errors and protects it during navigation', async () => {
    request
      .mockRejectedValueOnce({
        status: 400,
        details: { biography: ['Choose a shorter bio.'] },
      })
      .mockRejectedValueOnce(new Error('offline'));
    const { user } = setup();
    await open(user);
    await user.type(screen.getByLabelText('Bio'), ' More.');
    await user.click(screen.getByRole('button', { name: 'Save profile' }));
    expect(await screen.findByText('Choose a shorter bio.')).toBeVisible();
    expect(screen.getByLabelText('Bio')).toHaveAttribute(
      'aria-invalid',
      'true',
    );
    await user.click(screen.getByRole('button', { name: 'Save profile' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Your changes are still here',
    );
    expect(screen.getByLabelText('Bio')).toHaveValue('Music after dark. More.');
    await user.click(screen.getByRole('link', { name: 'Another page' }));
    const dialog = screen.getByRole('dialog', {
      name: 'Discard profile changes?',
    });
    expect(dialog).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Keep editing' }));
    expect(screen.getByLabelText('Bio')).toHaveValue('Music after dark. More.');
    await user.click(screen.getByRole('link', { name: 'Another page' }));
    await user.click(screen.getByRole('button', { name: 'Discard changes' }));
    expect(screen.getByRole('heading', { name: 'Another page' })).toBeVisible();
  });

  it('uploads multipart, previews the selected file and reloads a stable avatar URL', async () => {
    const profile = { ...first, avatar_url: '/api/v1/users/nightwave/avatar/' };
    const previous = new Blob(['previous'], { type: 'image/png' });
    const updated = new Blob(['updated'], { type: 'image/png' });
    const selected = new File(['selected'], 'avatar.png', {
      type: 'image/png',
    });
    request
      .mockResolvedValueOnce(previous)
      .mockResolvedValueOnce(profile)
      .mockResolvedValueOnce(updated);
    const { user } = setup(() => profile);
    await open(user);
    await screen.findByRole('img', { name: 'Avatar preview' });
    await user.upload(screen.getByLabelText('Avatar'), selected);
    expect(makeUrl).toHaveBeenCalledWith(selected);
    await user.selectOptions(
      screen.getByLabelText('Profile visibility'),
      'private',
    );
    await user.click(screen.getByRole('button', { name: 'Save profile' }));
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Profile saved.',
    );
    const form = request.mock.calls[1][1].payload;
    expect([...form.keys()]).toEqual(['private', 'avatar']);
    expect(form.get('private')).toBe('true');
    expect(form.get('avatar').name).toBe('avatar.png');
    await waitFor(() => expect(makeUrl).toHaveBeenCalledWith(updated));
    expect(request.mock.calls.map(([operation]) => operation)).toEqual([
      'users_avatar_retrieve',
      'me_partial_update',
      'users_avatar_retrieve',
    ]);
  });

  it('drops the old draft, preview and save response after an account switch', async () => {
    let profile = first;
    let finish;
    request.mockImplementation(
      () => new Promise((resolve) => (finish = resolve)),
    );
    const { user, cache } = setup(() => profile);
    await open(user);
    await user.type(screen.getByLabelText('Bio'), ' Private draft.');
    await user.upload(
      screen.getByLabelText('Avatar'),
      new File(['preview'], 'avatar.png', { type: 'image/png' }),
    );
    await user.click(screen.getByRole('button', { name: 'Save profile' }));
    const { signal } = request.mock.calls[0][1];
    act(() => {
      profile = second;
      session.forget();
      session.set({ access: 'second', refresh: 'second-refresh' });
    });
    expect(signal.aborted).toBe(true);
    expect(releaseUrl).toHaveBeenCalledWith('blob:avatar-1');
    await open(user);
    expect(screen.getByLabelText('Bio')).toHaveValue('Music at dawn.');
    expect(
      screen.queryByRole('img', { name: 'Avatar preview' }),
    ).not.toBeInTheDocument();
    await act(async () => finish({ ...first, biography: 'Old save response' }));
    expect(cache.getQueryData(['account'])).toBeUndefined();
    expect(screen.getByLabelText('Bio')).toHaveValue('Music at dawn.');
  });
});
