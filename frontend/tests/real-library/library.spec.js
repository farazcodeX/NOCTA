import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
const first = '44444444-4444-4444-8444-000000000001';
const second = '44444444-4444-4444-8444-000000000004';
async function login(page, username = 'm3_listener', destination = '/library') {
  await page.addInitScript(() =>
    localStorage.setItem('nocta-appearance', 'dark'),
  );
  await page.goto(`/auth/sign-in?returnTo=${encodeURIComponent(destination)}`);
  await page.getByLabel('Username', { exact: true }).fill(username);
  await page
    .getByLabel('Password', { exact: true })
    .fill('Night-music-4829!long');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(new RegExp(destination + '$'));
  await page.evaluate(() => (document.documentElement.dataset.theme = 'dark'));
}
async function api(page, operation, options = {}) {
  return page.evaluate(
    async ({ operation, options }) => {
      const { authClient } = await import('/src/authentication/client.js');
      try {
        return { data: await authClient().request(operation, options) };
      } catch (error) {
        return { status: error.status };
      }
    },
    { operation, options },
  );
}
async function visit(page, path) {
  await page.evaluate((path) => {
    history.pushState({}, '', path);
    window.dispatchEvent(new PopStateEvent('popstate'));
  }, path);
}
async function shot(page, name) {
  await page.evaluate(() => {
    window.scrollTo(0, 0);
    document.activeElement?.blur();
  });
  await page.screenshot({
    path: `docs/screenshots/m6/${name}.png`,
    fullPage: true,
  });
}
test('real library owner journey, likes, incremental items, conflict, playback and deletion', async ({
  page,
}) => {
  test.setTimeout(120000);
  await page.setViewportSize({ width: 1440, height: 960 });
  await login(page);
  await expect(page.getByText('No playlists yet')).toBeVisible();
  await expect(page.getByText('No liked tracks yet')).toBeVisible();
  await shot(page, 'empty-library');
  await visit(page, `/track/${first}`);
  await page
    .getByRole('button', { name: 'Like Midnight Run', exact: true })
    .click();
  await expect(
    page.getByRole('button', { name: 'Unlike Midnight Run', exact: true }),
  ).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('link', { name: 'Library', exact: true }).click();
  await expect(page.getByRole('link', { name: /Midnight Run/ })).toBeVisible();
  await page
    .getByRole('button', { name: 'Create playlist', exact: true })
    .click();
  await page.getByLabel('Title', { exact: true }).fill('Night archive');
  await page
    .getByLabel('Description', { exact: true })
    .fill('The tracks worth keeping.');
  const artwork = await page.request.get(`/api/v1/tracks/${first}/artwork/`);
  expect(artwork.ok()).toBe(true);
  await page.getByLabel('Artwork (optional)').setInputFiles({
    name: 'cover.png',
    mimeType: 'image/png',
    buffer: await artwork.body(),
  });
  await shot(page, 'create-playlist');
  // Refresh can render the Library card before PlaylistForm finishes navigating.
  // Hold the actual likes refetch to exercise that intermediate state reliably.
  let releaseLikes;
  const likesRefresh = new Promise((resolve) => {
    releaseLikes = resolve;
  });
  const likesUrl = '**/api/v1/me/likes/**';
  await page.route(likesUrl, async (route) => {
    await likesRefresh;
    await route.continue();
  });
  const created = page.waitForResponse(
    (response) =>
      response.request().method() === 'POST' &&
      new URL(response.url()).pathname === '/api/v1/playlists/',
  );
  try {
    await page
      .getByRole('dialog')
      .getByRole('button', { name: 'Create playlist', exact: true })
      .click();
    await expect(
      page.getByRole('heading', {
        name: 'Night archive',
        exact: true,
        level: 3,
      }),
    ).toBeVisible();
    await expect(page).toHaveURL(/\/library$/);
  } finally {
    releaseLikes();
    await page.unrouteAll({ behavior: 'wait' });
  }
  const response = await created;
  expect(response.status()).toBe(201);
  const { id } = await response.json();
  await expect(page).toHaveURL(new RegExp(`/playlists/${id}$`));
  await expect(
    page.getByRole('heading', {
      name: 'Night archive',
      exact: true,
      level: 1,
    }),
  ).toBeVisible();
  await visit(page, `/track/${first}`);
  await page
    .getByRole('button', { name: 'Add to playlist: Midnight Run', exact: true })
    .click();
  await shot(page, 'playlist-selection');
  await page
    .getByRole('dialog')
    .getByRole('button', { name: 'Night archive', exact: true })
    .click();
  await expect(
    page.getByRole('status').filter({ hasText: 'Added to playlist.' }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Close Add to playlist' }).click();
  const retrieved = await api(page, 'playlists_retrieve', {
    parameters: { id },
  });
  expect(retrieved).toHaveProperty('data');
  let detail = retrieved.data;
  expect(detail.can_edit_items).toBe(true);
  await api(page, 'playlists_items_create', {
    parameters: { id },
    payload: { revision: detail.revision, track: second },
  });
  await visit(page, `/playlists/${id}`);
  await expect(
    page.getByRole('button', { name: 'Move Bare horizons up' }),
  ).toBeEnabled();
  await page.getByRole('button', { name: 'Move Bare horizons up' }).click();
  await expect(
    page.getByRole('status').filter({ hasText: 'Playlist updated.' }),
  ).toBeVisible();
  detail = (await api(page, 'playlists_retrieve', { parameters: { id } })).data;
  expect(detail.tracks).toEqual([second, first]);
  await shot(page, 'reordered-playlist');
  // Another client changes revision while this UI still holds its previous snapshot.
  await api(page, 'playlists_items_partial_update', {
    parameters: { id },
    payload: { revision: detail.revision, track: first, position: 0 },
  });
  await page.getByRole('button', { name: 'Move Midnight Run up' }).click();
  await expect(page.getByRole('alert')).toContainText('changed elsewhere');
  await expect(
    page.getByRole('button', { name: 'Move Midnight Run up' }),
  ).toBeDisabled();
  await page
    .getByRole('button', { name: 'Edit playlist', exact: true })
    .click();
  await page
    .getByLabel('Title', { exact: true })
    .fill('Night archive, revised');
  await shot(page, 'edit-playlist');
  await page.getByRole('button', { name: 'Save changes', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Night archive, revised' }),
  ).toBeVisible();
  await shot(page, 'playlist-detail-dark');
  await page.setViewportSize({ width: 375, height: 960 });
  await shot(page, 'playlist-detail-mobile');
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await page
    .getByRole('button', {
      name: 'Remove Bare horizons from playlist',
      exact: true,
    })
    .click();
  await expect(page.getByRole('link', { name: /Bare horizons/ })).toHaveCount(
    0,
  );
  await page
    .getByRole('button', { name: 'Play Midnight Run', exact: true })
    .click();
  await expect
    .poll(() =>
      page
        .locator('audio')
        .evaluate((audio) => !audio.paused && audio.currentTime > 0),
    )
    .toBe(true);
  await page.getByRole('link', { name: 'Library', exact: true }).click();
  await expect(page.locator('audio')).toHaveCount(1);
  await expect
    .poll(() => page.locator('audio').evaluate((audio) => !audio.paused))
    .toBe(true);
  await shot(page, 'library-mobile-player');
  await page.setViewportSize({ width: 1440, height: 960 });
  await shot(page, 'library-dark');
  await shot(page, 'liked-tracks');
  await shot(page, 'playlist-collection');
  await page.evaluate(() => (document.documentElement.dataset.theme = 'light'));
  await shot(page, 'library-light');
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await page
    .getByRole('button', { name: 'Unlike Midnight Run', exact: true })
    .click();
  await expect(page.getByRole('link', { name: /Midnight Run/ })).toHaveCount(0);
  await page.getByRole('link', { name: /Night archive, revised/ }).click();
  await page
    .getByRole('button', { name: 'Delete playlist', exact: true })
    .click();
  await page
    .getByRole('dialog')
    .getByRole('button', { name: 'Delete playlist', exact: true })
    .click();
  await expect(page).toHaveURL(/\/library$/);
  expect(
    (await api(page, 'playlists_retrieve', { parameters: { id } })).status,
  ).toBe(404);
});
test('editor and viewer capabilities, private tracks and stale DELETE JSON', async ({
  page,
}) => {
  await login(page, 'm3_composer');
  const owner = (await api(page, 'me_retrieve')).data;
  const playlist = (
    await api(page, 'playlists_create', {
      payload: { title: 'Shared editorial', visibility: 'public' },
    })
  ).data;
  const listener = await api(page, 'users_list', {
    query: { search: 'm3_listener' },
  });
  // Resolve the editor UUID through the existing public profile API in the fixture DB.
  expect(owner.id).toBeTruthy();
  const editorId = listener.data?.results?.find(
    (user) => user.username === 'm3_listener',
  )?.id;
  if (!editorId) throw new Error('Editor profile unavailable');
  await api(page, 'playlists_collaborators_update', {
    parameters: { id: playlist.id },
    payload: { user: editorId },
  });
  await page.getByRole('link', { name: 'Account', exact: true }).click();
  await page.getByRole('button', { name: /sign out/i }).click();
  await login(page, 'm3_listener', `/playlists/${playlist.id}`);
  expect(
    (await api(page, 'playlists_retrieve', { parameters: { id: playlist.id } }))
      .data.can_edit_items,
  ).toBe(true);
  await expect(
    page.getByRole('button', { name: 'Edit playlist', exact: true }),
  ).toHaveCount(0);
  expect(
    (
      await api(page, 'playlists_partial_update', {
        parameters: { id: playlist.id },
        payload: { title: 'Denied' },
      })
    ).status,
  ).toBe(403);
  expect(
    (
      await api(page, 'playlists_items_create', {
        parameters: { id: playlist.id },
        payload: { revision: 0, track: '44444444-4444-4444-8444-000000000002' },
      })
    ).status,
  ).toBe(400);
  expect(
    (
      await api(page, 'playlists_items_create', {
        parameters: { id: playlist.id },
        payload: { revision: 0, track: first },
      })
    ).data.revision,
  ).toBe(1);
  expect(
    (
      await api(page, 'playlists_items_destroy', {
        parameters: { id: playlist.id },
        payload: { revision: 0, track: first },
      })
    ).status,
  ).toBe(409);
  expect(
    (
      await api(page, 'playlists_items_destroy', {
        parameters: { id: playlist.id },
        payload: { revision: 1, track: first },
      })
    ).data.revision,
  ).toBe(2);
  await page.getByRole('link', { name: 'Account', exact: true }).click();
  await page.getByRole('button', { name: /sign out/i }).click();
  await page.goto(`/playlists/${playlist.id}`);
  expect(
    (await api(page, 'playlists_retrieve', { parameters: { id: playlist.id } }))
      .data.can_edit_items,
  ).toBe(false);
  await expect(
    page.getByRole('button', { name: 'Delete playlist', exact: true }),
  ).toHaveCount(0);
});
