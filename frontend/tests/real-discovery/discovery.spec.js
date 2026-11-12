import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
const backend = process.env.NOCTA_TEST_API_ORIGIN || 'http://127.0.0.1:8003';
test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url());
    const response = await route.fetch({
      url: backend + url.pathname + url.search,
      headers: { ...route.request().headers(), host: url.host },
    });
    await route.fulfill({ response });
  });
});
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
    .getByRole('navigation', { name: 'Desktop navigation' })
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
    .getByRole('navigation', { name: 'Desktop navigation' })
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
    const url = new URL(route.request().url());
    await route.fulfill({
      response: await route.fetch({
        url: backend + url.pathname + url.search,
        headers: { ...route.request().headers(), host: url.host },
      }),
    });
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
            .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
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
          .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
          .analyze()
      ).violations,
    ).toEqual([]);
    await page.unroute('**/api/v1/search/**', failed);
    await page.getByRole('button', { name: 'Try again' }).click();
    await expect(page.getByText('No results yet')).toBeVisible();
  });
}
