import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
test('real public catalog, search, categories, filters, paging and history', async ({
  page,
}) => {
  const streaming = [];
  page.on('request', (request) => {
    if (/stream|playback-ticket/.test(request.url()))
      streaming.push(request.url());
  });
  await page.goto('/');
  const trending = page.getByRole('region', { name: 'Trending now' });
  await expect(
    trending.getByText('M3 Aurora 14', { exact: true }),
  ).toBeVisible();
  await page.getByRole('link', { name: 'Explore music' }).click();
  await expect(page).toHaveURL(/discover/);
  await page.getByLabel('Browse order').selectOption('recent');
  await page
    .getByRole('button', { name: 'Load more tracks', exact: true })
    .click();
  await expect(
    page
      .getByRole('region', { name: 'Tracks' })
      .getByText('M3 Aurora 00', { exact: true }),
  ).toBeVisible();
  await page
    .getByRole('region', { name: 'Genres', exact: true })
    .getByRole('link', { name: /ambient/ })
    .click();
  await expect(page).toHaveURL(/genre=ambient/);
  await expect(
    page.getByRole('button', { name: 'Clear genre: ambient ×' }),
  ).toBeVisible();
  await page.goto('/search?q=aurora&type=track');
  await expect(
    page
      .getByRole('region', { name: 'Search results' })
      .getByText('M3 Aurora 14', { exact: true }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Load more results' }).click();
  await expect(page.getByText('M3 Aurora 00', { exact: true })).toBeVisible();
  await page.getByLabel('Sort results').selectOption('oldest');
  await expect(page).toHaveURL(/ordering=oldest/);
  await page.getByRole('button', { name: 'Artists', exact: true }).click();
  await page
    .getByRole('searchbox', { name: 'Search catalog' })
    .fill('m3_composer');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await expect(
    page
      .getByRole('region', { name: 'Search results' })
      .getByText('m3_composer', { exact: true }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Playlists', exact: true }).click();
  await page.getByRole('searchbox', { name: 'Search catalog' }).fill('aurora');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await expect(
    page.getByText('M3 Aurora Collection', { exact: true }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Profiles', exact: true }).click();
  await page
    .getByRole('searchbox', { name: 'Search catalog' })
    .fill('m3_composer');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await expect(
    page
      .getByRole('region', { name: 'Search results' })
      .getByText('m3_composer', { exact: true }),
  ).toBeVisible();
  await page
    .getByRole('searchbox', { name: 'Search catalog' })
    .fill('absentzzzzzzzz');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await expect(page.getByText('No results yet')).toBeVisible();
  await page.goBack();
  await expect(
    page.getByRole('searchbox', { name: 'Search catalog' }),
  ).toHaveValue('m3_composer');
  await page.goForward();
  await expect(
    page.getByRole('searchbox', { name: 'Search catalog' }),
  ).toHaveValue('absentzzzzzzzz');
  expect(streaming).toEqual([]);
});
test('rapid category changes and debounced edits preserve search state and history', async ({
  page,
}) => {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 6 });
  try {
    await page.goto('/search?q=aurora&type=track');
    await expect(page.getByText('M3 Aurora 14', { exact: true })).toBeVisible();
    const input = page.getByRole('searchbox', { name: 'Search catalog' });
    const results = page.getByRole('region', { name: 'Search results' });
    await page.getByRole('button', { name: 'Artists', exact: true }).click();
    await input.fill('m3_composer');
    await page.getByRole('button', { name: 'Search', exact: true }).click();
    await expect(page).toHaveURL(
      (url) =>
        url.searchParams.get('q') === 'm3_composer' &&
        url.searchParams.get('type') === 'artist',
    );
    await expect(
      results.getByText('m3_composer', { exact: true }),
    ).toBeVisible();
    await page.getByRole('button', { name: 'Profiles', exact: true }).click();
    // Let the actual debounce submit the next edit while the category is changing.
    await input.fill('absentzzzzzzzz');
    await expect(page).toHaveURL(
      (url) =>
        url.searchParams.get('q') === 'absentzzzzzzzz' &&
        url.searchParams.get('type') === 'profile',
    );
    await expect(
      results.getByText('No results yet', { exact: true }),
    ).toBeVisible();
    await page.goBack();
    await expect(input).toHaveValue('m3_composer');
    await expect(
      page.getByRole('button', { name: 'Profiles', exact: true }),
    ).toHaveAttribute('aria-pressed', 'true');
    await page.goForward();
    await expect(input).toHaveValue('absentzzzzzzzz');
    await expect(
      results.getByText('No results yet', { exact: true }),
    ).toBeVisible();
    await page.getByRole('button', { name: 'Clear', exact: true }).click();
    await expect(input).toHaveValue('');
    await expect(
      page.getByText('Search for tracks, artists, profiles or playlists.', {
        exact: true,
      }),
    ).toBeVisible();
  } finally {
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 1 });
    await cdp.detach();
  }
});
test('real track filters and public catalog remain available across sign in and logout', async ({
  page,
}) => {
  await page.goto(
    '/search?q=aurora&type=track&genre=ambient&tag=night&ordering=recent',
  );
  await expect(
    page.getByRole('status').filter({ hasText: '14 results' }),
  ).toBeVisible();
  await page.getByText('Filter tracks by genre or tag').click();
  await page
    .getByRole('region', { name: 'Genres', exact: true })
    .getByRole('button', { name: /jazz/ })
    .click();
  await expect(
    page.getByRole('status').filter({ hasText: '1 results' }),
  ).toBeVisible();
  await page.goto('/auth/sign-in');
  await page.getByLabel('Username', { exact: true }).fill('m3_composer');
  await page
    .getByLabel('Password', { exact: true })
    .fill('Night-music-4829!long');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Welcome, m3_composer.' }),
  ).toBeVisible();
  await page
    .getByRole('navigation', { name: 'Main navigation' })
    .getByRole('link', { name: 'Home', exact: true })
    .click();
  await expect(
    page
      .getByRole('region', { name: 'Trending now' })
      .getByText('M3 Aurora 14', { exact: true }),
  ).toBeVisible();
  await expect(page.getByText('M3 Private Secret')).toHaveCount(0);
  await page
    .getByRole('link', { name: 'Account', exact: true })
    .first()
    .click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page).toHaveURL('http://127.0.0.1:5173/auth/sign-in');
  await page
    .getByRole('navigation', { name: 'Main navigation' })
    .getByRole('link', { name: 'Home', exact: true })
    .click();
  await expect(
    page
      .getByRole('region', { name: 'Trending now' })
      .getByText('M3 Aurora 14', { exact: true }),
  ).toBeVisible();
  await expect(page.getByText('M3 Private Secret')).toHaveCount(0);
});
test('temporary transport failure can be retried without fabricated results', async ({
  page,
}) => {
  let failed = true;
  await page.route('**/api/v1/search/**', async (route) => {
    if (failed)
      return route.fulfill({
        status: 503,
        json: {
          error: { code: 'unavailable', message: 'Unavailable', details: {} },
        },
      });
    await route.fallback();
  });
  await page.goto('/search?q=aurora');
  await expect(page.getByRole('alert')).toBeVisible();
  failed = false;
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.getByText('M3 Aurora 14', { exact: true })).toBeVisible();
});
for (const width of [375, 393, 768, 1024, 1440]) {
  test(`real discovery/search accessibility at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    for (const path of ['/', '/discover', '/search?q=aurora&type=track']) {
      await page.goto(path);
      await expect(
        page.getByText('M3 Aurora 14', { exact: true }).first(),
      ).toBeVisible();
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
      expect(
        (
          await new AxeBuilder({ page })
            .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
            .analyze()
        ).violations,
      ).toEqual([]);
      await page.screenshot({
        path: `/tmp/nocta-m3-${width}-${path === '/' ? 'home' : path.startsWith('/discover') ? 'discover' : 'search'}.png`,
        fullPage: true,
      });
    }
    await page.goto('/search?q=aurora&type=track');
    await page.getByLabel('Sort results').selectOption('oldest');
    await page.getByText('Filter tracks by genre or tag').click();
    await page
      .getByRole('region', { name: 'Genres', exact: true })
      .getByRole('button', { name: /jazz/ })
      .click();
    await expect(
      page.getByRole('status').filter({ hasText: '1 results' }),
    ).toBeVisible();
    await page.goto('/search?q=absentzzzzzzzz');
    await expect(page.getByText('No results yet')).toBeVisible();
    let release;
    const gate = new Promise((resolve) => {
      release = resolve;
    });
    const delayed = async (route) => {
      await gate;
      await route.fallback();
    };
    await page.route('**/api/v1/search/**', delayed);
    await page.goto('/search?q=aurora&type=artist');
    await expect(
      page.getByRole('status').filter({ hasText: 'Loading Results' }),
    ).toBeVisible();
    release();
    await expect(page.getByText('m3_composer', { exact: true })).toBeVisible();
    await page.unroute('**/api/v1/search/**', delayed);
    const failed = (route) =>
      route.fulfill({
        status: 503,
        json: {
          error: { code: 'unavailable', message: 'Unavailable', details: {} },
        },
      });
    await page.route('**/api/v1/search/**', failed);
    await page.goto('/search?q=temporaryfailure&type=playlist');
    await expect(page.getByRole('alert')).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    expect(
      (
        await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
          .analyze()
      ).violations,
    ).toEqual([]);
    await page.unroute('**/api/v1/search/**', failed);
    await page.getByRole('button', { name: 'Try again' }).click();
    await expect(page.getByText('No results yet')).toBeVisible();
  });
}

test('additive identities, real images and missing metadata match the actual API', async ({
  page,
}) => {
  const browse = await page.request.get(
    '/api/v1/discovery/tracks/?page_size=100',
  );
  expect(browse.status()).toBe(200);
  const catalog = await browse.json();
  const latest = catalog.results.find(
    (track) => track.title === 'M3 Aurora 14',
  );
  expect(
    latest.artist_details.some(
      (artist) => artist.name === 'Mira Vale' && artist.avatar_url,
    ),
  ).toBe(true);
  const missing = catalog.results.find(
    (track) => track.title === 'M3 Aurora 00',
  );
  expect(missing.artist_details).toEqual([]);
  expect(missing.artwork_url).toBeNull();
  await page.goto('/search?q=aurora&type=track');
  const result = page.locator('.search-result').filter({
    has: page.getByRole('heading', { name: 'M3 Aurora 14', exact: true }),
  });
  await expect(result.locator('img')).toBeVisible();
  await expect
    .poll(
      () =>
        result
          .locator('img')
          .evaluate((img) => (img.complete ? img.naturalWidth : 0)),
      {
        message:
          'Real track artwork must finish loading at its expected resolution',
      },
    )
    .toBe(400);
  await page.goto('/discover?mode=oldest');
  await expect(
    page
      .getByRole('region', { name: 'Tracks' })
      .getByText('M3 Aurora 00', { exact: true }),
  ).toBeVisible();
  await expect(
    page
      .getByRole('region', { name: 'Tracks' })
      .locator('.cover-card')
      .filter({ hasText: 'M3 Aurora 00' })
      .locator('img'),
  ).toHaveCount(0);
});

test('real populated Home screenshot evidence', async ({ page }, testInfo) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  for (const [width, height] of [
    [393, 852],
    [1440, 1114],
  ]) {
    await page.setViewportSize({ width, height });
    await page.goto('/');
    await expect(
      page
        .getByRole('region', { name: 'Trending now' })
        .getByText('M3 Aurora 14', { exact: true }),
    ).toBeVisible();
    await expect(page.locator('.collection-loading')).toHaveCount(0);
    await expect(page.locator('.collection-error')).toHaveCount(0);
    await page.evaluate(() =>
      document.querySelectorAll('img').forEach((img) => {
        img.loading = 'eager';
      }),
    );
    await expect
      .poll(() =>
        page.evaluate(() =>
          [...document.images].every(
            (img) => img.complete && img.naturalWidth > 0,
          ),
        ),
      )
      .toBe(true);
    const path =
      process.env.NOCTA_CAPTURE_SCREENSHOTS === '1'
        ? `docs/screenshots/live-${width}.png`
        : testInfo.outputPath(`live-${width}.png`);
    await page.screenshot({ path, fullPage: true });
  }
});

for (const width of [375, 768, 1024, 1440]) {
  test(`M21 Discovery shelves at ${width}px preserve playback and navigation`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({
      reducedMotion: 'reduce',
      colorScheme: width === 768 ? 'light' : 'dark',
    });
    const recommendations = [];
    page.on('request', (request) => {
      if (
        new URL(request.url()).pathname.endsWith('/discovery/recommendations/')
      )
        recommendations.push(request.url());
    });
    await page.goto('/discover?mode=recent');
    const tracks = page.getByRole('region', { name: 'Tracks', exact: true });
    await expect(
      tracks.getByRole('link', { name: /Midnight Run/ }),
    ).toBeVisible();
    await expect(page.getByRole('region', { name: 'For you' })).toHaveCount(0);
    expect(recommendations).toHaveLength(0);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);

    const shelf = tracks.getByRole('group', { name: 'Scroll tracks' });
    await shelf.focus();
    await expect(shelf).toBeFocused();
    await page.keyboard.press('ArrowRight');
    await shelf.getByRole('link').last().focus();
    await expect
      .poll(() => shelf.evaluate((node) => node.scrollLeft))
      .toBeGreaterThan(0);
    await shelf.getByRole('link', { name: /Midnight Run/ }).focus();
    await expect(
      shelf.getByRole('link', { name: /Midnight Run/ }),
    ).toBeFocused();

    if (width === 375) {
      await tracks
        .getByRole('button', { name: 'Add Midnight Run to queue' })
        .click();
      await tracks
        .getByRole('button', { name: 'Play Midnight Run', exact: true })
        .click();
      const audio = page.locator('audio');
      await expect
        .poll(() =>
          audio.evaluate((node) => !node.paused && node.currentTime > 0),
        )
        .toBe(true);
      const source = await audio.getAttribute('src');
      await tracks.getByRole('link', { name: /Midnight Run/ }).click();
      await expect(
        page.getByRole('heading', { level: 1, name: 'Midnight Run' }),
      ).toBeVisible();
      await page.getByRole('link', { name: 'Back to discovery' }).click();
      await expect(page).toHaveURL(/discover\?mode=recent$/);
      await expect(audio).toHaveAttribute('src', source);
      await expect(
        tracks.getByRole('button', { name: 'Pause Midnight Run', exact: true }),
      ).toBeVisible();
      await page.getByRole('button', { name: 'Open queue' }).click();
      await expect(
        page
          .getByRole('dialog', { name: 'Queue' })
          .getByText('Midnight Run', { exact: true }),
      ).toBeVisible();
    }

    await page.goto('/auth/sign-in?returnTo=/discover');
    await page.getByLabel('Username', { exact: true }).fill('m3_listener');
    await page
      .getByLabel('Password', { exact: true })
      .fill('Night-music-4829!long');
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    await expect(page).toHaveURL(/\/discover$/);
    await expect(tracks).toBeVisible();
    await page
      .getByRole('link', { name: 'View profile for m3_composer', exact: true })
      .click();
    const follow = page.getByRole('button', {
      name: 'Follow @m3_composer',
      exact: true,
    });
    const following = page.getByRole('button', {
      name: 'Following @m3_composer',
      exact: true,
    });
    await expect(follow.or(following)).toBeVisible();
    if (await following.isVisible()) await following.click();
    await follow.click();
    await expect(
      page.getByRole('button', { name: 'Following @m3_composer' }),
    ).toBeVisible();
    const response = page.waitForResponse(
      (entry) =>
        new URL(entry.url()).pathname.endsWith('/discovery/recommendations/') &&
        entry.ok(),
    );
    await page.getByRole('link', { name: 'Discover', exact: true }).click();
    const payload = await response;
    await testInfo.attach('recommendation-response-bytes', {
      body: String((await payload.body()).length),
      contentType: 'text/plain',
    });
    const personalized = page.getByRole('region', { name: 'For you' });
    await expect(
      personalized.getByText('From an account you follow').first(),
    ).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    expect(
      (await new AxeBuilder({ page }).include('main').analyze()).violations,
    ).toEqual([]);
    await page.screenshot({ path: testInfo.outputPath('discovery.png') });
    await page
      .getByRole('link', { name: 'View profile for m3_composer', exact: true })
      .click();
    await page
      .getByRole('button', { name: 'Following @m3_composer', exact: true })
      .click();
    await expect(
      page.getByRole('button', { name: 'Follow @m3_composer', exact: true }),
    ).toBeVisible();
    await page.getByRole('link', { name: 'Discover', exact: true }).click();
    await expect(personalized).toHaveCount(0);
  });
}
