import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { resolve } from 'node:path';
const id = (suffix) =>
  `44444444-4444-4444-8444-${String(suffix).padStart(12, '0')}`;
const path = (suffix = 1) => `/track/${id(suffix)}`;
const api = (suffix = 1) => `/api/v1/tracks/${id(suffix)}/`;
async function signIn(page, username = 'm3_listener', returnTo = path()) {
  await page.goto(`/auth/sign-in?returnTo=${encodeURIComponent(returnTo)}`);
  await page.getByLabel('Username', { exact: true }).fill(username);
  await page
    .getByLabel('Password', { exact: true })
    .fill('Night-music-4829!long');
  const response = page.waitForResponse(
    (response) =>
      response.url().endsWith('/auth/login/') &&
      response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  const pair = await (await response).json();
  await expect(page).toHaveURL(
    new RegExp(returnTo.replaceAll('?', '\\?') + '$'),
  );
  return pair;
}
async function shot(page, testInfo, name) {
  const target = process.env.NOCTA_CAPTURE_SCREENSHOTS
    ? resolve('docs/screenshots', `m4-${name}.png`)
    : testInfo.outputPath(`${name}.png`);
  await page.screenshot({ path: target, fullPage: false });
}
async function loaded(page) {
  await expect(
    page.getByRole('heading', { level: 1, name: 'Midnight Run' }),
  ).toBeVisible();
  await expect
    .poll(() =>
      page
        .locator('.track-artwork img')
        .evaluate((image) => image.complete && image.naturalWidth),
    )
    .toBe(400);
  await expect(page.locator('.track-comments > li')).toHaveCount(10);
}
test('public detail, artist/artwork, comment paging and timestamp ordering; real navigation and refresh', async ({
  page,
}) => {
  const excluded = [];
  page.on('request', (request) => {
    const pathname = new URL(request.url()).pathname;
    if (
      pathname.startsWith('/api/v1/') &&
      /stream|playback|tickets/.test(pathname)
    )
      excluded.push(request.url());
  });
  await page.goto('/discover?mode=recent&tag=synthwave');
  await page.evaluate(() => window.scrollTo(0, 200));
  await page.getByRole('link', { name: /Midnight Run/ }).click();
  await loaded(page);
  expect(await page.evaluate(() => scrollY)).toBe(0);
  await expect(
    page.getByRole('link', { name: 'Mira Vale', exact: true }),
  ).toHaveAttribute('href', '/profiles/m3_composer');
  await expect
    .poll(() =>
      page
        .locator('.track-artists img')
        .evaluate((image) => image.complete && image.naturalWidth),
    )
    .toBe(400);
  await expect(page.locator('.track-facts')).toContainText('4:05');
  await expect(
    page
      .locator('.track-comments')
      .getByText('Night note 25.', { exact: false }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Load more comments' }).click();
  await expect(page.locator('.track-comments > li')).toHaveCount(20);
  await page.getByRole('button', { name: 'Load more comments' }).click();
  await expect(page.locator('.track-comments > li')).toHaveCount(26);
  await page.getByLabel('Sort comments').selectOption('timestamp_ms');
  await expect(page.locator('.track-comments > li').first()).toContainText(
    'Night note 00.',
  );
  await expect(page.getByLabel('At 0:32', { exact: true })).toBeVisible();
  await expect(page.getByLabel('At 0:32', { exact: true })).toHaveRole(
    'button',
  );
  await page.getByRole('link', { name: 'Back to discovery' }).click();
  await expect(page).toHaveURL(/mode=recent&tag=synthwave/);
  await page.goto('/search?q=Midnight&type=track');
  await page.getByRole('link', { name: /Midnight Run/ }).click();
  await loaded(page);
  await page.getByRole('link', { name: 'Back to search' }).click();
  await expect(page).toHaveURL(/search\?q=Midnight&type=track/);
  await page.goto('/profiles/m3_composer?section=credits');
  await page.getByRole('link', { name: /Midnight Run/ }).click();
  await loaded(page);
  await page.getByRole('link', { name: 'Back to profile' }).click();
  await expect(page).toHaveURL(/profiles\/m3_composer\?section=credits$/);

  await page.goto(path());
  await loaded(page);
  await page.reload();
  await loaded(page);
  await page.goto('http://127.0.0.1:4173' + path());
  await loaded(page);
  await page.reload();
  await loaded(page);
  expect(excluded).toEqual([]);
});
test('private, deleted and missing are indistinguishable to visitors; authenticated owner art; session logout and refresh', async ({
  page,
}) => {
  for (const suffix of [2, 3, 99]) {
    await page.goto(path(suffix));
    await expect(
      page.getByRole('heading', { name: 'Track unavailable' }),
    ).toBeVisible();
    await expect(page.locator('main')).not.toContainText('studio notes');
  }
  await signIn(page, 'm3_composer', path(2));
  await expect(
    page.getByRole('heading', { name: 'Private studio notes' }),
  ).toBeVisible();
  await expect(page.locator('.track-visibility')).toHaveText('private');
  await expect
    .poll(() =>
      page
        .locator('.track-artwork img')
        .evaluate((image) => image.complete && image.naturalWidth),
    )
    .toBe(400);
  await expect(
    page.getByRole('button', { name: 'Repost', exact: true }),
  ).toBeDisabled();
  await expect(page.getByLabel('Join the conversation')).toHaveCount(0);
  await page.getByRole('link', { name: 'Account', exact: true }).click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await page.goto(path(2));
  await expect(
    page.getByRole('heading', { name: 'Track unavailable' }),
  ).toBeVisible();
  await signIn(page, 'm3_listener', path(2));
  await expect(
    page.getByRole('heading', { name: 'Track unavailable' }),
  ).toBeVisible();
  await page.goto(path());
  await loaded(page); // signed-in public read
  await page.reload();
  await loaded(page); // memory-only login is gone
  await expect(
    page.getByRole('link', { name: 'Sign in to repost' }),
  ).toBeVisible();
});
test('real missing artwork and artists, broken artwork, empty comments, malformed ID', async ({
  page,
}) => {
  await page.goto(path(4));
  await expect(
    page.getByRole('heading', { name: 'Bare horizons' }),
  ).toBeVisible();
  await expect(page.getByText('Artist details unavailable')).toBeVisible();
  await expect(page.locator('.track-artwork img')).toHaveCount(0);
  await expect(
    page.getByRole('heading', { name: 'No comments yet' }),
  ).toBeVisible();
  await page.goto(path(5));
  await expect(
    page.getByRole('heading', { name: 'Broken cover study' }),
  ).toBeVisible();
  await expect(page.locator('.track-artwork img')).toHaveCount(0);
  const requests = [];
  page.on('request', (request) => {
    if (request.url().includes('/api/v1/tracks/not-a-uuid'))
      requests.push(request.url());
  });
  await page.goto('/track/not-a-uuid');
  await expect(
    page.getByRole('heading', { name: 'Track unavailable' }),
  ).toBeVisible();
  expect(requests).toEqual([]);
});
test('real comments, millisecond contract, idempotency, invalid and anonymous writes, repost on/off and authoritative counts', async ({
  page,
  request,
}, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const anonymousComment = await request.post(api() + 'comments/', {
    data: { body: 'Anonymous forbidden' },
  });
  expect(anonymousComment.status()).toBe(401);
  expect((await request.put(api() + 'repost/')).status()).toBe(401);
  const pair = await signIn(page);
  await loaded(page);
  const headers = { Authorization: `Bearer ${pair.access}` };
  const before = await (await request.get(api(), { headers })).json();
  await page
    .getByLabel('Join the conversation')
    .fill('A real M4 comment at a specific moment.');
  await page.getByLabel('Timestamp (optional)').fill('1:32.250');
  await shot(page, testInfo, 'comment-entry-1440');
  const creation = page.waitForResponse(
    (r) => r.url().endsWith('/comments/') && r.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Post comment', exact: true }).click();
  const created = await creation;
  expect(created.status()).toBe(201);
  expect(created.request().postDataJSON()).toEqual({
    body: 'A real M4 comment at a specific moment.',
    timestamp_ms: 92250,
  });
  const dto = await created.json();
  expect(dto.timestamp_ms).toBe(92250);
  expect(dto.timestamp).toBe(92.25);
  await expect(
    page.getByText('Comment posted.', { exact: true }),
  ).toBeVisible();
  await expect(page.locator('.track-comments')).toContainText(
    'A real M4 comment at a specific moment.',
  );
  const replay = await request.post(api() + 'comments/', {
    headers: {
      ...headers,
      'Idempotency-Key': created.request().headers()['idempotency-key'],
    },
    data: created.request().postDataJSON(),
  });
  expect((await replay.json()).id).toBe(dto.id);
  for (const data of [
    { body: 'Inconsistent', timestamp: 1, timestamp_ms: 2000 },
    { body: 'Outside duration', timestamp_ms: 246000 },
    { body: 'Negative', timestamp_ms: -1 },
    { body: '  ' },
  ])
    expect(
      (await request.post(api() + 'comments/', { headers, data })).status(),
    ).toBe(400);
  await expect(page.locator('.track-actions')).toContainText(
    `${before.social.comments_count + 1} comments`,
  );
  const repost = page.getByRole('button', { name: 'Repost', exact: true });
  await expect(repost).toHaveAttribute('aria-pressed', 'false');
  await page.evaluate(() => window.scrollTo(0, 0));
  await shot(page, testInfo, 'repost-inactive-1440');
  await repost.click();
  await expect(
    page.getByRole('button', { name: 'Reposted', exact: true }),
  ).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.track-actions')).toContainText(
    `${before.social.reposts_count + 1} reposts`,
  );
  await page.evaluate(() => window.scrollTo(0, 0));
  await shot(page, testInfo, 'repost-active-1440');
  const active = await (await request.get(api(), { headers })).json();
  expect(active.social.reposted).toBe(true);
  await page.getByRole('button', { name: 'Reposted', exact: true }).click();
  await expect(
    page.getByRole('button', { name: 'Repost', exact: true }),
  ).toHaveAttribute('aria-pressed', 'false');
  await expect(page.locator('.track-actions')).toContainText(
    `${before.social.reposts_count} reposts`,
  );
});
test('temporary transport failure, retry, failed mutations preserve drafts/state', async ({
  page,
  context,
}) => {
  await signIn(page);
  await loaded(page);
  await context.setOffline(true);
  await page.getByRole('button', { name: 'Repost', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText(
    'Repost wasn’t confirmed',
  );
  await expect(
    page.getByRole('button', { name: 'Repost', exact: true }),
  ).toHaveAttribute('aria-pressed', 'false');
  await page.getByLabel('Join the conversation').fill('Preserve this draft.');
  await page.getByRole('button', { name: 'Post comment', exact: true }).click();
  await expect(page.getByLabel('Join the conversation')).toHaveValue(
    'Preserve this draft.',
  );
  await expect(
    page.getByText('Your comment wasn’t confirmed.', { exact: false }),
  ).toBeVisible();
  await context.setOffline(false);
  await page.getByRole('button', { name: 'Post comment', exact: true }).click();
  await expect(
    page.getByText('Comment posted.', { exact: true }),
  ).toBeVisible();
  // Abort a transport, then retry the actual endpoint; no substitute API responses.
  await page.route('**/api/v1/tracks/*/', (route) => route.abort('failed'));
  await page.goto(path(4));
  await expect(
    page.getByRole('heading', { name: 'Couldn’t load this track' }),
  ).toBeVisible();
  await page.unroute('**/api/v1/tracks/*/');
  await page.getByRole('button', { name: 'Try again', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Bare horizons' }),
  ).toBeVisible();
});
for (const width of [375, 393, 768, 1024, 1440])
  test(`responsive, accessible detail at ${width}px`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    await signIn(page);
    await loaded(page);
    await page.emulateMedia({ reducedMotion: 'reduce' });
    expect(
      await page
        .locator('.track-detail')
        .evaluate((element) => getComputedStyle(element).animationName),
    ).toBe('none');
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    if ([393, 1440].includes(width)) {
      await page.evaluate(() => window.scrollTo(0, 0));
      await shot(page, testInfo, `detail-${width}`);
      await page.locator('.track-discussion').scrollIntoViewIfNeeded();
      await shot(page, testInfo, `comments-${width}`);
    }
    await page.getByLabel('Join the conversation').focus();
    await expect(page.getByLabel('Join the conversation')).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(page.getByLabel('Timestamp (optional)')).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(
      page.getByRole('button', { name: 'Post comment', exact: true }),
    ).toBeFocused();
    expect(
      await page
        .getByRole('button', { name: 'Post comment', exact: true })
        .evaluate((e) => getComputedStyle(e).outlineStyle),
    ).not.toBe('none');
    if (width === 393) {
      await page
        .getByLabel('Join the conversation')
        .fill('A little space to breathe at 1:32.');
      await shot(page, testInfo, 'comment-entry-393');
    }
    expect(
      await page
        .getByLabel('Join the conversation')
        .evaluate((element) => getComputedStyle(element).fontSize),
    ).toBe('16px');
    await page.getByRole('button', { name: 'Reduce transparency' }).click();
    expect(
      await page
        .locator('.track-actions')
        .evaluate((element) => getComputedStyle(element).backdropFilter),
    ).toBe('none');
    await page.addStyleTag({ content: 'html { font-size: 200% !important; }' });

    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await expect(
      page.getByRole('button', { name: 'Post comment', exact: true }),
    ).toBeEnabled();
  });
test('real loading and unavailable evidence', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  // Gate only timing; the response is served unchanged by real Django after release.
  let release;
  const gate = new Promise((resolve) => {
    release = resolve;
  });
  await page.route('**/api/v1/tracks/*/', async (route) => {
    await gate;
    await route.continue();
  });
  await page.goto(path());
  await expect(page.getByLabel('Loading track detail')).toBeVisible();
  await shot(page, testInfo, 'loading-1440');
  release();
  await loaded(page);
  await page.unroute('**/api/v1/tracks/*/');
  await page.goto(path(99));
  await expect(
    page.getByRole('heading', { name: 'Track unavailable' }),
  ).toBeVisible();
  await shot(page, testInfo, 'unavailable-1440');
});

for (const theme of ['light', 'dark']) {
  test(`real track and account theme evidence: ${theme}`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
    await signIn(page);
    await loaded(page);
    for (const width of [375, 1440]) {
      await page.setViewportSize({ width, height: 960 });
      await page.evaluate(() => window.scrollTo(0, 0));
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
      await page.screenshot({
        path: `docs/screenshots/global-redesign/track-${theme}-${width}.png`,
        fullPage: true,
      });
    }
    await page.emulateMedia({ contrast: 'more' });
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    await page.emulateMedia({ contrast: 'no-preference' });
    await page
      .getByRole('navigation', { name: 'Main navigation' })
      .getByRole('link', { name: 'Account', exact: true })
      .click();
    await expect(
      page.getByRole('heading', { name: 'Welcome, m3_listener.' }),
    ).toBeVisible();
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    await page.screenshot({
      path: `docs/screenshots/global-redesign/account-authenticated-${theme}-1440.png`,
      fullPage: true,
    });
    await page.emulateMedia({ contrast: 'more' });
    await page.getByRole('button', { name: 'Appearance and settings' }).click();
    await expect(
      page.getByRole('button', {
        name: 'Light / Dark appearance',
        exact: true,
      }),
    ).toHaveAttribute('aria-pressed', String(theme === 'dark'));
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  });
}
