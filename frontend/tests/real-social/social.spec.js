import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
const profile = '/profiles/m3_composer';
const track = '44444444-4444-4444-8444-000000000001';
async function login(page, username = 'm3_listener', destination = profile) {
  await page.goto(`/auth/sign-in?returnTo=${encodeURIComponent(destination)}`);
  await page.getByLabel('Username', { exact: true }).fill(username);
  await page
    .getByLabel('Password', { exact: true })
    .fill('Night-music-4829!long');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(
    new RegExp(destination.replaceAll('?', '\\?') + '$'),
  );
  await expect(
    page.getByRole('heading', { name: 'Mira Vale', exact: true }),
  ).toBeVisible();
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
async function shot(page, name) {
  if (process.env.NOCTA_CAPTURE_M7 === '1')
    await page.screenshot({
      path: `docs/screenshots/m7/${name}.png`,
      fullPage: true,
    });
}
test('real public profile, artist attribution and ownership are distinct, privacy and relationships paginate', async ({
  page,
}) => {
  await page.addInitScript(() =>
    localStorage.setItem('nocta-appearance', 'dark'),
  );
  await page.setViewportSize({ width: 1440, height: 960 });
  const metadataReads = [];
  page.on('request', (request) => {
    if (
      /^\/api\/v1\/tracks\/[0-9a-f-]+\/$/.test(new URL(request.url()).pathname)
    )
      metadataReads.push(request.url());
  });
  await page.goto(profile);
  await expect(
    page.getByRole('heading', { name: 'Mira Vale', exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole('link', { name: 'Sign in to follow' }),
  ).toBeVisible();
  await expect(page.getByRole('link', { name: /Midnight Run/ })).toBeVisible();
  await expect(
    page.getByRole('link', { name: /Private studio notes/ }),
  ).toHaveCount(0);
  expect(metadataReads).toHaveLength(0);
  await shot(page, 'profile-dark-tracks');
  await page.getByRole('link', { name: 'Credits', exact: true }).click();
  await expect(page.getByRole('link', { name: /Guest session/ })).toBeVisible();
  await page.getByRole('link', { name: 'Uploads', exact: true }).click();
  await expect(page.getByRole('link', { name: /Guest session/ })).toHaveCount(
    0,
  );
  await page.getByRole('link', { name: '15 followers', exact: true }).click();
  await expect(page.locator('.social-people li')).toHaveCount(12);
  await page.getByRole('button', { name: 'Load more followers' }).click();
  await expect(page.locator('.social-people li')).toHaveCount(15);
  await expect(page.getByRole('link', { name: /m7_hidden/ })).toHaveCount(0);
  await shot(page, 'followers');
  await page.getByRole('link', { name: '15 following', exact: true }).click();
  await expect(page.locator('.social-people li')).toHaveCount(12);
  await page.getByRole('button', { name: 'Load more following' }).click();
  await expect(page.locator('.social-people li')).toHaveCount(15);
  await page.goto('/profiles/m7_hidden');
  await expect(
    page.getByRole('heading', { name: 'Profile unavailable' }),
  ).toBeVisible();
  expect(
    (
      await api(page, 'users_retrieve', {
        parameters: { username: 'm7_hidden' },
      })
    ).status,
  ).toBe(404);
  expect(
    (
      await api(page, 'users_follow_update', {
        parameters: { username: 'm3_composer' },
      })
    ).status,
  ).toBe(401);
  await page.goto('/profiles/m7_empty');
  await expect(
    page.getByRole('heading', { name: 'm7_empty', level: 1 }),
  ).toBeVisible();
  await expect(page.getByText('No uploads yet')).toBeVisible();
  await shot(page, 'empty-profile');
  await page.goto('/feed');
  await expect(page).toHaveURL(/auth\/sign-in\?returnTo=%2Ffeed/);
});
test('real follow/unfollow, authoritative counts, feed, M6 actions and continuous playback', async ({
  page,
}) => {
  await page.addInitScript(() =>
    localStorage.setItem('nocta-appearance', 'dark'),
  );
  await page.setViewportSize({ width: 1440, height: 960 });
  await login(page);
  const followControl = page.getByRole('button', {
    name: 'Follow @m3_composer',
    exact: true,
  });
  await followControl.focus();
  await expect(followControl).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(
    page.getByRole('button', { name: 'Following @m3_composer', exact: true }),
  ).toHaveAttribute('aria-pressed', 'true');
  await expect(
    page.getByRole('link', { name: '16 followers', exact: true }),
  ).toBeVisible();
  await shot(page, 'following-state');
  expect(
    (
      await api(page, 'users_follow_update', {
        parameters: { username: 'm3_composer' },
      })
    ).data,
  ).toBeUndefined();
  expect(
    (
      await api(page, 'users_retrieve', {
        parameters: { username: 'm3_composer' },
      })
    ).data.social.followers_count,
  ).toBe(16);
  await page
    .getByRole('button', { name: 'Like Midnight Run', exact: true })
    .click();
  await expect(
    page.getByRole('button', { name: 'Unlike Midnight Run', exact: true }),
  ).toHaveAttribute('aria-pressed', 'true');
  const playlist = (
    await api(page, 'playlists_create', {
      payload: { title: 'M7 listening', visibility: 'private' },
    })
  ).data;
  await page
    .getByRole('button', { name: 'Add to playlist: Midnight Run', exact: true })
    .click();
  await page
    .getByRole('dialog')
    .getByRole('button', { name: 'M7 listening', exact: true })
    .click();
  await expect(
    page.getByRole('status').filter({ hasText: 'Added to playlist.' }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Close Add to playlist' }).click();
  expect(
    (await api(page, 'playlists_retrieve', { parameters: { id: playlist.id } }))
      .data.tracks,
  ).toContain(track);
  await page
    .getByRole('button', { name: 'Play Midnight Run', exact: true })
    .click();
  await expect
    .poll(() =>
      page.locator('audio').evaluate((a) => !a.paused && a.currentTime > 0),
    )
    .toBe(true);
  await page
    .getByRole('link', { name: /Midnight Run/ })
    .first()
    .click();
  await expect(
    page.getByRole('heading', { name: 'Midnight Run', exact: true, level: 1 }),
  ).toBeVisible();
  await expect(
    page.getByRole('link', { name: 'Mira Vale', exact: true }),
  ).toHaveAttribute('href', profile);
  await page.getByRole('link', { name: 'Mira Vale', exact: true }).click();
  await expect
    .poll(() => page.locator('audio').evaluate((a) => !a.paused))
    .toBe(true);
  await page.getByRole('link', { name: 'Account', exact: true }).click();
  await page
    .getByRole('link', { name: 'Following activity', exact: true })
    .click();
  await expect(
    page.getByRole('heading', { name: 'Following', level: 1 }),
  ).toBeVisible();
  await expect(page.locator('.social-activity li')).not.toHaveCount(0);
  await shot(page, 'following-feed');
  await expect(page.locator('audio')).toHaveCount(1);
  await page
    .locator('.social-activity')
    .getByRole('link', { name: '@m3_composer', exact: true })
    .first()
    .click();
  await page
    .getByRole('button', { name: 'Following @m3_composer', exact: true })
    .click();
  await expect(
    page.getByRole('button', { name: 'Follow @m3_composer', exact: true }),
  ).toHaveAttribute('aria-pressed', 'false');
  await expect(
    page.getByRole('link', { name: '15 followers', exact: true }),
  ).toBeVisible();
  await page.getByRole('link', { name: 'Account', exact: true }).click();
  await page
    .getByRole('link', { name: 'View public profile', exact: true })
    .click();
  await expect(page.getByText('Your public profile')).toBeVisible();
  expect(
    (
      await api(page, 'users_follow_update', {
        parameters: { username: 'm3_listener' },
      })
    ).status,
  ).toBe(400);
  await expect(
    page.getByRole('button', { name: /Follow @m3_listener/ }),
  ).toHaveCount(0);
});
for (const width of [375, 768, 1440])
  for (const theme of ['dark', 'light'])
    test(`profile accessibility and layout ${width}px ${theme}`, async ({
      page,
    }) => {
      await page.addInitScript(
        (mode) => localStorage.setItem('nocta-appearance', mode),
        theme,
      );
      await page.setViewportSize({ width, height: 960 });
      await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
      await page.goto(profile);
      await expect(
        page.getByRole('heading', { name: 'Mira Vale', exact: true }),
      ).toBeVisible();
      await expect(
        page.getByRole('link', { name: /Midnight Run/ }),
      ).toBeVisible();
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
      await shot(page, `profile-${width}-${theme}`);
      await page.addStyleTag({ content: 'html{font-size:200% !important}' });
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
      await page.addStyleTag({ content: 'html{font-size:100% !important}' });
      await page.getByRole('link', { name: 'Activity', exact: true }).click();
      await expect(page.locator('.social-activity li')).not.toHaveCount(0);
      await shot(page, `profile-activity-${width}-${theme}`);
      await page.addStyleTag({ content: 'html{font-size:200% !important}' });
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
    });
test('real profile transport failure, retry and loading feedback', async ({
  page,
}) => {
  let fail = true;
  await page.route('**/api/v1/users/m3_composer/', async (route) => {
    if (fail) await route.abort('failed');
    else await route.continue();
  });
  await page.goto(profile);
  await expect(
    page.getByRole('heading', { name: 'Profile unavailable' }),
  ).toBeVisible();
  fail = false;
  await page.getByRole('button', { name: 'Try again', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Mira Vale', exact: true }),
  ).toBeVisible();
  await page.unrouteAll();
  await page.route('**/api/v1/users/m7_empty/', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 600));
    await route.continue();
  });
  await page.goto('/profiles/m7_empty');
  await expect(
    page.getByText('Loading profile', { exact: true }),
  ).toBeVisible();
  await shot(page, 'profile-loading');
  await expect(page.getByText('No uploads yet')).toBeVisible();
});

for (const width of [375, 768, 1024, 1440]) {
  test(`M22 artist overview and co-credits at ${width}px`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize({ width, height: 940 });
    await page.emulateMedia({
      reducedMotion: 'reduce',
      colorScheme: width === 768 ? 'light' : 'dark',
    });
    await page.goto(profile);
    const featured = page.getByRole('region', { name: 'Featured tracks' });
    const latest = page.getByRole('region', { name: 'Latest release' });
    const related = page.getByRole('region', { name: 'Related artists' });
    await expect(
      featured.getByRole('link', { name: /Midnight Run/ }),
    ).toBeVisible();
    await expect(
      latest.getByRole('link', { name: 'Guest session' }),
    ).toBeVisible();
    await expect(
      page.getByRole('img', { name: 'Avatar for @m3_composer' }),
    ).toBeVisible();
    await expect(related.getByRole('link', { name: /m3_guest/ })).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    expect(
      (await new AxeBuilder({ page }).include('main').analyze()).violations,
    ).toEqual([]);
    await page.screenshot({
      path: testInfo.outputPath('artist.png'),
      fullPage: true,
    });

    if (width !== 375) return;
    await page.getByRole('link', { name: 'Uploads', exact: true }).click();
    await expect(
      page.getByRole('link', { name: /Midnight Run/ }),
    ).toBeVisible();
    await expect(
      page.getByRole('link', { name: 'Guest session', exact: false }),
    ).toHaveCount(0);
    await page.getByRole('link', { name: 'Credits', exact: true }).click();
    await expect(
      page.getByRole('link', { name: /Guest session/ }),
    ).toBeVisible();

    await login(page);
    const follow = page.getByRole('button', {
      name: 'Follow @m3_composer',
      exact: true,
    });
    const following = page.getByRole('button', {
      name: 'Following @m3_composer',
      exact: true,
    });
    await follow.click();
    await expect(following).toBeVisible();
    await featured
      .getByRole('button', { name: 'Play Midnight Run', exact: true })
      .click();
    const audio = page.locator('audio');
    await expect
      .poll(() =>
        audio.evaluate((node) => !node.paused && node.currentTime > 0),
      )
      .toBe(true);
    const source = await audio.getAttribute('src');
    await featured
      .getByRole('button', { name: 'Add Guest session to queue' })
      .click();
    await featured.getByRole('link', { name: /Midnight Run/ }).click();
    await expect(
      page.getByRole('heading', { level: 1, name: 'Midnight Run' }),
    ).toBeVisible();
    await page.getByRole('link', { name: 'Back to profile' }).click();
    await expect(following).toBeVisible();
    await expect(audio).toHaveAttribute('src', source);
    const artistLink = related.getByRole('link', { name: /m3_guest/ });
    await artistLink.focus();
    await expect(artistLink).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(
      page.getByRole('heading', { level: 1, name: /m3_guest/ }),
    ).toBeVisible();
    await page.getByRole('link', { name: 'Back to artist' }).click();
    await expect(following).toBeVisible();
    await expect(audio).toHaveAttribute('src', source);
    await page.getByRole('button', { name: 'Open queue' }).click();
    await expect(
      page
        .getByRole('dialog', { name: 'Queue' })
        .getByText('Guest session', { exact: true }),
    ).toBeVisible();
    await page.getByRole('button', { name: 'Close Queue' }).click();
    await page.getByRole('link', { name: 'Discover', exact: true }).click();
    await expect(page.getByRole('region', { name: 'For you' })).toBeVisible();
    await page.goBack();
    await expect(following).toBeVisible();
    await following.click();
    await expect(follow).toBeVisible();
    await page.getByRole('link', { name: 'Discover', exact: true }).click();
    await expect(page.getByRole('region', { name: 'For you' })).toHaveCount(0);
    await login(page);
    await expect(follow).toBeVisible();
  });
}
