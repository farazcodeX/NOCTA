import { beforeEach, it, expect, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { QueryClientProvider } from '@tanstack/react-query';
import { createQueryCache } from '../../application/query';
import { session } from '../../authentication/session';
import Profile from './Profile';
import { ActivityList } from './ActivityList';
import { profileName, validUsername } from './data';
const { request, highlightsRequest } = vi.hoisted(() => ({
  request: vi.fn(),
  highlightsRequest: vi.fn(),
}));
vi.mock('../../authentication/client', async (original) => ({
  ...(await original()),
  authClient: () => ({ request, anonymous: highlightsRequest }),
}));
const person = {
  id: 'target',
  username: 'composer',
  first_name: 'Mira',
  last_name: 'Vale',
  biography: 'Music after dark.',
  avatar_url: null,
  social: { following: false, followers_count: 2, following_count: 3 },
};
const empty = { count: 0, results: [], next: null };
function mount(path = '/profiles/composer') {
  return render(
    <QueryClientProvider client={createQueryCache()}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/profiles/:username" element={<Profile />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
beforeEach(() => {
  session.forget();
  request.mockReset();
  highlightsRequest.mockReset().mockResolvedValue({
    tracks: [],
    latest: null,
    related_artists: [],
    track_order: 'recent',
  });
  request.mockImplementation(async (operation) =>
    operation === 'users_retrieve'
      ? person
      : operation === 'me_retrieve'
        ? { id: 'me', username: 'listener' }
        : empty,
  );
});
it('uses real identity fields and allows Unicode usernames without inventing artist status', () => {
  expect(profileName({ username: 'x', first_name: '', last_name: '' })).toBe(
    'x',
  );
  expect(validUsername('موسیقی')).toBe(true);
  expect(validUsername('../me')).toBe(false);
});
it('renders a public profile without a badge and offers contextual sign in', async () => {
  mount('/profiles/composer?section=uploads#profile-section-title');
  expect(
    await screen.findByRole('heading', { name: 'Mira Vale' }),
  ).toBeVisible();
  expect(
    screen.getByRole('link', { name: 'Sign in to follow' }),
  ).toHaveAttribute(
    'href',
    '/auth/sign-in?returnTo=%2Fprofiles%2Fcomposer%3Fsection%3Duploads%23profile-section-title',
  );
  expect(screen.getByRole('link', { name: '2 followers' })).toHaveAttribute(
    'href',
    '/profiles/composer?section=followers',
  );
  expect(await screen.findByText('No uploads yet')).toBeVisible();
  expect(screen.queryByText(/verified artist/i)).not.toBeInTheDocument();
});
it('shows own-profile context without a self-follow button', async () => {
  session.set({ access: 'test', refresh: 'test' });
  request.mockImplementation(async (op) =>
    op === 'users_retrieve'
      ? person
      : op === 'me_retrieve'
        ? { id: 'target' }
        : empty,
  );
  mount();
  expect(await screen.findByText('Your public profile')).toBeVisible();
  expect(
    screen.queryByRole('button', { name: /Follow/ }),
  ).not.toBeInTheDocument();
});
it('handles absent optional names, biography and avatar', async () => {
  request.mockImplementation(async (op) =>
    op === 'users_retrieve'
      ? { ...person, first_name: '', last_name: '', biography: '' }
      : empty,
  );
  mount();
  expect(
    await screen.findByRole('heading', { name: 'composer', level: 1 }),
  ).toBeVisible();
  expect(screen.queryByRole('img')).not.toBeInTheDocument();
});
it('keeps following authoritative and blocks repeated pending submissions', async () => {
  session.set({ access: 'test', refresh: 'test' });
  let finish;
  let followed = false;
  request.mockImplementation(async (op) =>
    op === 'users_retrieve'
      ? { ...person, social: { ...person.social, following: followed } }
      : op === 'me_retrieve'
        ? { id: 'me' }
        : op === 'users_follow_update'
          ? new Promise(
              (resolve) =>
                (finish = () => {
                  followed = true;
                  resolve();
                }),
            )
          : empty,
  );
  mount();
  const button = await screen.findByRole('button', {
    name: 'Follow @composer',
  });
  await waitFor(() => expect(button).toBeEnabled());
  await userEvent.click(button);
  expect(
    screen.getByRole('button', { name: 'Updating… @composer' }),
  ).toBeDisabled();
  finish();
  expect(
    await screen.findByRole('button', { name: 'Following @composer' }),
  ).toHaveAttribute('aria-pressed', 'true');
  expect(
    request.mock.calls.filter(([op]) => op === 'users_follow_update'),
  ).toHaveLength(1);
});
it('shows forbidden follow failure and retains the unconfirmed state', async () => {
  session.set({ access: 'test', refresh: 'test' });
  request.mockImplementation(async (op) => {
    if (op === 'users_follow_update') throw { status: 403 };
    return op === 'users_retrieve'
      ? person
      : op === 'me_retrieve'
        ? { id: 'me' }
        : empty;
  });
  mount();
  const button = await screen.findByRole('button', {
    name: 'Follow @composer',
  });
  await waitFor(() => expect(button).toBeEnabled());
  await userEvent.click(button);
  expect(await screen.findByRole('alert')).toHaveTextContent('not permitted');
  expect(
    screen.getByRole('button', { name: 'Follow @composer' }),
  ).toHaveAttribute('aria-pressed', 'false');
});
it('lists relationships and requests the next validated page', async () => {
  request.mockImplementation(async (op, options) =>
    op === 'users_retrieve'
      ? person
      : op === 'users_followers_list'
        ? {
            count: 13,
            next:
              options.query.page === 1
                ? 'http://localhost:3000/api/v1/users/composer/followers/?page=2'
                : null,
            results: [
              {
                ...person,
                id: String(options.query.page),
                username: 'listener' + options.query.page,
              },
            ],
          }
        : empty,
  );
  mount('/profiles/composer?section=followers');
  expect(
    await screen.findByRole('link', { name: /listener1/ }),
  ).toHaveAttribute('href', '/profiles/listener1');
  await userEvent.click(
    screen.getByRole('button', { name: 'Load more followers' }),
  );
  expect(await screen.findByRole('link', { name: /listener2/ })).toBeVisible();
});
it('separates credited tracks from uploads using artists filter', async () => {
  mount('/profiles/composer?section=credits');
  expect(
    await screen.findByRole('heading', { name: 'Credited tracks' }),
  ).toBeVisible();
  await waitFor(() =>
    expect(request).toHaveBeenCalledWith(
      'tracks_list',
      expect.objectContaining({
        query: expect.objectContaining({
          artists: 'target',
          visibility: 'public',
          status: 'published',
        }),
      }),
    ),
  );
});
it('shows loading and unavailable states without exposing hidden profile data', async () => {
  request.mockImplementation(() => new Promise(() => {}));
  const view = mount();
  expect(screen.getByText('Loading profile')).toBeInTheDocument();
  view.unmount();
  request.mockRejectedValue({ status: 404 });
  mount();
  expect(
    await screen.findByRole('heading', { name: 'Profile unavailable' }),
  ).toBeVisible();
  expect(
    screen.queryByRole('button', { name: /Follow/ }),
  ).not.toBeInTheDocument();
});
it('links actual activity authors, targets and timestamps', () => {
  render(
    <MemoryRouter>
      <ActivityList
        result={{
          items: [
            {
              id: 'event',
              actor_name: 'composer',
              kind: 'publish_track',
              track: 'track',
              track_title: 'Blue Hours',
              created_at: '2026-11-17T10:00:00Z',
            },
          ],
        }}
      />
    </MemoryRouter>,
  );
  expect(screen.getByRole('link', { name: '@composer' })).toHaveAttribute(
    'href',
    '/profiles/composer',
  );
  expect(screen.getByRole('link', { name: 'Blue Hours' })).toHaveAttribute(
    'href',
    '/track/track',
  );
  expect(screen.getByText('published')).toBeVisible();
});
it('discards a pending follow result after an account boundary', async () => {
  session.set({ access: 'test', refresh: 'test' });
  let finish;
  request.mockImplementation(async (operation) =>
    operation === 'users_follow_update'
      ? new Promise((resolve) => {
          finish = resolve;
        })
      : operation === 'users_retrieve'
        ? person
        : operation === 'me_retrieve'
          ? { id: 'me' }
          : empty,
  );
  mount();
  const follow = await screen.findByRole('button', {
    name: 'Follow @composer',
  });
  await waitFor(() => expect(follow).toBeEnabled());
  await userEvent.click(follow);
  session.forget();
  expect(
    await screen.findByRole('link', { name: 'Sign in to follow' }),
  ).toBeVisible();
  const reads = request.mock.calls.filter(
    ([operation]) => operation === 'users_retrieve',
  ).length;
  finish();
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(
    request.mock.calls.filter(([operation]) => operation === 'users_retrieve'),
  ).toHaveLength(reads);
  expect(screen.queryByText('Following this profile.')).not.toBeInTheDocument();
});

it('presents ranked and dated public music with real co-credit links', async () => {
  const track = {
    id: 'catalogue-release',
    title: 'Quiet Tide',
    published_at: '2026-11-02T00:00:00Z',
    duration: 63,
    artist_details: [{ name: 'Mira Vale' }],
  };
  highlightsRequest.mockResolvedValue({
    latest: track,
    tracks: [track],
    track_order: 'popular',
    related_artists: [{ id: 'duet', username: 'duet', name: 'Duet' }],
  });
  mount();
  expect(
    await screen.findByRole('heading', { name: 'Popular tracks' }),
  ).toBeVisible();
  expect(
    screen.getByRole('link', { name: /Quiet Tide.*Mira Vale/ }),
  ).toHaveAttribute('href', '/track/catalogue-release');
  expect(screen.getByRole('region', { name: 'Latest release' })).toBeVisible();
  expect(screen.getByRole('link', { name: 'Duet' })).toHaveAttribute(
    'href',
    '/profiles/duet',
  );
  expect(
    request.mock.calls.some(([operation]) => operation === 'users_tracks_list'),
  ).toBe(false);
});

it('keeps the catalog usable when highlights are unavailable', async () => {
  highlightsRequest.mockRejectedValue(new Error('offline'));
  mount();
  expect(
    await screen.findByText('Artist highlights unavailable'),
  ).toBeVisible();
  expect(await screen.findByText('No uploads yet')).toBeVisible();
});
