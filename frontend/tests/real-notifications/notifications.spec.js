import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
const track = '44444444-4444-4444-8444-000000000001';
async function login(page, username, path = '/notifications') {
  await page.bringToFront();
  await page.goto(`/auth/sign-in?returnTo=${encodeURIComponent(path)}`);
  await page.getByLabel('Username', { exact: true }).fill(username);
  await page
    .getByLabel('Password', { exact: true })
    .fill('Night-music-4829!long');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.locator('main h1')).toBeVisible();
  await expect(page).not.toHaveURL(/auth\/sign-in/);
}
async function api(page, operation, options = {}) {
  return page.evaluate(
    async ({ operation, options }) => {
      const { authClient } = await import('/src/authentication/client.js');
      return authClient().request(operation, options);
    },
    { operation, options },
  );
}
async function visit(page, path) {
  await page.bringToFront();
  await page.evaluate((path) => {
    history.pushState({}, '', path);
    dispatchEvent(new PopStateEvent('popstate'));
  }, path);
  await expect(page.locator('main h1')).toHaveText(
    path.startsWith('/notifications') ? 'Notifications' : /^Welcome,/,
  );
  await page.waitForLoadState('networkidle');
  await expect(page.locator('main .placeholder')).toHaveCount(0);
}
async function shot(page, name) {
  if (name !== 'destination-comment')
    await page.evaluate(() => window.scrollTo(0, 0));
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `docs/screenshots/m8/${name}.png` });
}
async function clear(page) {
  let rows;
  do {
    rows = await api(page, 'notifications_list', { query: { page_size: 100 } });
    for (const item of rows.results)
      await api(page, 'notifications_destroy', { parameters: { id: item.id } });
  } while (rows.next);
}
test('real follow, likes, comments, reposts, read navigation and uninterrupted audio', async ({
  page,
  context,
}) => {
  const actor = await context.newPage();
  await login(actor, 'm3_listener', '/profiles/m3_composer');
  await actor
    .getByRole('button', { name: 'Follow @m3_composer', exact: true })
    .click();
  await expect(
    actor.getByRole('button', { name: 'Following @m3_composer', exact: true }),
  ).toBeEnabled();
  await login(page, 'm3_composer', `/track/${track}`);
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
  const source = await page
    .locator('audio')
    .evaluate((audio) => audio.currentSrc);
  await page.getByRole('button', { name: 'Appearance and settings' }).click();
  await expect(page.getByRole('link', { name: /Notifications/ })).toBeVisible();
  await page.getByRole('link', { name: /Notifications/ }).click();
  await expect(
    page
      .locator('.notification-summary')
      .getByText('1 unread', { exact: true }),
  ).toBeVisible();
  await page.getByRole('link', { name: "View @m3_listener's profile" }).click();
  await expect(page).toHaveURL(/profiles\/m3_listener$/);
  await shot(page, 'destination-profile');
  expect((await api(page, 'notifications_unread_count_retrieve')).count).toBe(
    0,
  );
  expect(
    await page
      .locator('audio')
      .evaluate((audio) => !audio.paused && audio.currentSrc),
  ).toBe(source);
  await api(actor, 'tracks_like_update', { parameters: { id: track } });
  await api(actor, 'tracks_repost_update', { parameters: { id: track } });
  const comment = await api(actor, 'tracks_comments_create', {
    parameters: { id: track },
    payload: { body: 'M8 real listening note', timestamp_ms: 12000 },
  });
  await visit(page, '/notifications');
  await expect(page.locator('.notification-row')).toHaveCount(4);
  await expect(
    page
      .locator('.notification-summary')
      .getByText('3 unread', { exact: true }),
  ).toBeVisible();
  const commentRow = page
    .locator('.notification-row')
    .filter({ hasText: 'commented on your track' });
  await commentRow
    .getByRole('link', { name: 'Midnight Run', exact: true })
    .click();
  await expect(page).toHaveURL(new RegExp(`comment=${comment.id}`));
  await expect(
    page.getByRole('region', { name: 'Linked comment' }),
  ).toContainText('M8 real listening note');
  await shot(page, 'destination-comment');
  expect(
    await page
      .locator('audio')
      .evaluate((audio) => !audio.paused && audio.currentSrc),
  ).toBe(source);
  await visit(page, '/notifications');
  await page
    .getByRole('button', { name: 'Mark all as read', exact: true })
    .click();
  await expect(
    page
      .locator('.notification-summary')
      .getByText('0 unread', { exact: true }),
  ).toBeVisible();
  await page
    .getByRole('combobox', { name: 'Show', exact: true })
    .selectOption('unread');
  await expect(
    page.getByText('No notifications yet', { exact: true }),
  ).toBeVisible();
  await page.reload();
  await expect(page).toHaveURL(/auth\/sign-in/);
  await login(page, 'm3_composer');
  expect((await api(page, 'notifications_unread_count_retrieve')).count).toBe(
    0,
  );
  await actor.close();
});
test('real followed-artist track and playlist publication, ownership and unavailable targets', async ({
  page,
  context,
}) => {
  const publisher = await context.newPage();
  await login(page, 'm3_listener');
  await login(publisher, 'm3_composer', '/account');
  await api(publisher, 'tracks_partial_update', {
    parameters: { id: '88888888-8888-4888-8888-000000000001' },
    payload: { status: 'published' },
  });
  const playlist = await api(publisher, 'playlists_create', {
    payload: { title: 'New music for dusk', visibility: 'public' },
  });
  await visit(page, '/notifications?category=music');
  await expect(page.locator('.notification-row')).toHaveCount(2);
  await shot(page, 'music-publications');
  await expect(
    page.getByRole('link', { name: 'A new horizon', exact: true }),
  ).toBeVisible();
  await page
    .getByRole('link', { name: 'New music for dusk', exact: true })
    .click();
  await expect(page).toHaveURL(new RegExp(`/playlists/${playlist.id}$`));
  await shot(page, 'destination-playlist');
  await visit(page, '/notifications?category=music');
  const row = page
    .locator('.notification-row')
    .filter({ hasText: 'A new horizon' });
  const pendingItem = (await api(page, 'notifications_list')).results.find(
    (item) => item.track === '88888888-8888-4888-8888-000000000001',
  );
  let release, started;
  const blocked = new Promise((resolve) => (release = resolve));
  const sent = new Promise((resolve) => (started = resolve));
  await page.route(
    `**/api/v1/notifications/${pendingItem.id}/`,
    async (route) => {
      if (route.request().method() === 'POST') {
        started();
        await blocked;
      }
      await route.continue();
    },
  );
  await row.getByRole('link', { name: 'A new horizon', exact: true }).click();
  await sent;
  await api(publisher, 'tracks_partial_update', {
    parameters: { id: '88888888-8888-4888-8888-000000000001' },
    payload: { visibility: 'private' },
  });
  release();
  await expect(page.getByRole('alert')).toContainText('no longer available');
  await expect(page.locator('.notification-row')).toHaveCount(1);
  await publisher.close();
});
for (const width of [375, 768, 1440])
  for (const theme of ['dark', 'light'])
    test(`notification states ${width}px ${theme}`, async ({
      page,
      context,
    }) => {
      await page.setViewportSize({ width, height: 960 });
      await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
      await page.addInitScript(
        (theme) => localStorage.setItem('nocta-appearance', theme),
        theme,
      );
      await login(page, 'm3_composer');
      await clear(page);
      await visit(page, '/account');
      await visit(page, '/notifications');
      await expect(
        page.getByText('No notifications yet', { exact: true }),
      ).toBeVisible();
      await shot(page, `${width}-${theme}-empty`);
      const actor = await context.newPage();
      await login(actor, 'm3_listener', '/account');
      for (let index = 0; index < 14; index++)
        await api(actor, 'tracks_comments_create', {
          parameters: { id: track },
          payload: { body: `A listening note ${width} ${theme} ${index}` },
        });
      await visit(page, '/account');
      await visit(page, '/notifications');
      await expect(page.locator('.notification-row')).toHaveCount(12);
      await shot(page, `${width}-${theme}-unread`);
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
      await page
        .getByRole('button', { name: 'Load more notifications', exact: true })
        .click();
      await expect(page.locator('.notification-row')).toHaveCount(14);
      const writes = [];
      page.on('request', (request) => {
        if (
          request.method() === 'POST' &&
          /notifications\/[0-9a-f-]+\/$/.test(new URL(request.url()).pathname)
        )
          writes.push(request.url());
      });
      const button = page
        .getByRole('button', { name: /Mark as read: notification from/ })
        .first();
      await button.evaluate((node) => {
        node.click();
        node.click();
      });
      await expect(
        page.locator('.notification-row[data-unread="false"]'),
      ).toHaveCount(1);
      expect(writes).toHaveLength(1);
      await shot(page, `${width}-${theme}-read`);
      await page
        .getByRole('combobox', { name: 'Show', exact: true })
        .selectOption('unread');
      await expect(page.locator('.notification-row')).toHaveCount(12);
      await shot(page, `${width}-${theme}-filtered`);
      await page
        .getByRole('button', { name: 'Appearance and settings' })
        .click();
      await shot(page, `${width}-${theme}-entry`);
      await page.keyboard.press('Escape');
      await page
        .getByRole('button', { name: 'Mark all as read', exact: true })
        .click();
      await expect(
        page
          .locator('.notification-summary')
          .getByText('0 unread', { exact: true }),
      ).toBeVisible();
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
      await page
        .getByRole('combobox', { name: 'Show', exact: true })
        .selectOption('read');
      await expect(page.locator('.notification-row').first()).toBeVisible();
      await page.locator('.notification-target').first().click();
      await expect(
        page.getByRole('heading', { name: 'Midnight Run', level: 1 }),
      ).toBeVisible();
      await shot(page, `${width}-${theme}-destination`);
      await visit(page, '/notifications');
      await page.evaluate(
        () => (document.documentElement.style.fontSize = '200%'),
      );
      await page.evaluate(() => document.fonts.ready);
      const layout = await page.evaluate(() => ({
        viewport: innerWidth,
        width: document.documentElement.scrollWidth,
        overflowing: [
          ...document.querySelectorAll(
            'main *, .floating-header *, .transport-bar *',
          ),
        ]
          .filter(
            (node) =>
              node.getClientRects().length &&
              node.getBoundingClientRect().right > innerWidth,
          )
          .map((node) => ({
            tag: node.tagName,
            className: node.className?.baseVal ?? node.className,
            text: node.textContent?.slice(0, 70),
            right: node.getBoundingClientRect().right,
            width: node.getBoundingClientRect().width,
          })),
      }));
      expect(layout.width, JSON.stringify(layout, null, 2)).toBeLessThanOrEqual(
        layout.viewport,
      );
      await shot(page, `${width}-${theme}-200-percent`);
      await actor.close();
    });
test('real transport errors and loading recovery preserve unread state', async ({
  page,
  context,
}) => {
  await page.setViewportSize({ width: 375, height: 960 });
  await login(page, 'm3_composer', '/account');
  const actor = await context.newPage();
  await login(actor, 'm3_listener', '/account');
  const comment = await api(actor, 'tracks_comments_create', {
    parameters: { id: track },
    payload: { body: 'An unread note through transport recovery' },
  });
  await page.bringToFront();
  const before = await api(page, 'notifications_list', {
    query: { status: 'unread', page_size: 100 },
  });
  const notification = before.results.find(
    (item) => item.comment === comment.id,
  );
  expect(notification).toBeDefined();
  const unreadIds = before.results.map((item) => item.id).sort();
  let release;
  let failures = 0;
  const pending = new Promise((resolve) => (release = resolve));
  const listUrl = '**/api/v1/notifications/?*';
  await page.evaluate(() => {
    window.__notificationRetryRequested = false;
    // Capture before React starts refetching; automatic requests must still fail.
    document.addEventListener(
      'click',
      (event) => {
        if (
          event.target
            .closest('.collection-error button')
            ?.textContent.trim() === 'Try again'
        )
          window.__notificationRetryRequested = true;
      },
      { capture: true },
    );
  });
  await page.route(listUrl, async (route) => {
    await pending;
    if (await page.evaluate(() => window.__notificationRetryRequested)) {
      await route.continue();
    } else {
      await route.abort('connectionfailed');
      failures++;
    }
  });
  try {
    await page.evaluate(() => {
      history.pushState({}, '', '/notifications');
      dispatchEvent(new PopStateEvent('popstate'));
    });
    await expect(
      page.getByText('Loading Notifications', { exact: true }),
    ).toBeVisible();
    await shot(page, '375-loading');
    release();
    const error = page.getByText('Couldn’t load notifications', {
      exact: true,
    });
    const retry = page.getByRole('button', { name: 'Try again', exact: true });
    await expect(error).toBeVisible();
    await expect(retry).toBeEnabled();
    await shot(page, '375-error');
    // Reproduce a focus-driven refresh in the failure-to-retry interval.
    const previousFailures = failures;
    await page.evaluate(() =>
      window.dispatchEvent(new Event('visibilitychange')),
    );
    await expect.poll(() => failures).toBeGreaterThan(previousFailures);
    await expect(error).toBeVisible();
    await expect(retry).toBeEnabled();
    const recovered = page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === '/api/v1/notifications/' &&
        response.request().method() === 'GET' &&
        response.ok(),
    );
    await retry.click();
    await recovered;
    await expect(error).not.toBeVisible();
    await expect(page.locator('.notification-list')).toBeVisible();
    await expect(page.locator('.notification-summary')).toContainText(
      `${before.count} unread`,
    );
    const after = await api(page, 'notifications_list', {
      query: { status: 'unread', page_size: 100 },
    });
    expect(after.results.map((item) => item.id).sort()).toEqual(unreadIds);
    expect((await api(page, 'notifications_unread_count_retrieve')).count).toBe(
      before.count,
    );
  } finally {
    release();
    await page.unrouteAll({ behavior: 'wait' });
    await api(page, 'notifications_destroy', {
      parameters: { id: notification.id },
    });
    await actor.close();
  }
});

test('failed real read request leaves unread state intact and can be retried', async ({
  page,
  context,
}) => {
  const actor = await context.newPage();
  await login(actor, 'm3_listener', '/account');
  await api(actor, 'tracks_comments_create', {
    parameters: { id: track },
    payload: { body: 'A read retry note' },
  });
  await login(page, 'm3_composer');
  await expect(
    page.locator('.notification-row[data-unread="true"]'),
  ).toHaveCount(1);
  const pending = (
    await api(page, 'notifications_list', { query: { status: 'unread' } })
  ).results[0];
  await page.route(`**/api/v1/notifications/${pending.id}/`, (route) =>
    route.abort(),
  );
  await page
    .getByRole('button', { name: /Mark as read: notification from/ })
    .first()
    .click();
  await expect(page.getByRole('alert')).toContainText('not confirmed');
  expect((await api(page, 'notifications_unread_count_retrieve')).count).toBe(
    1,
  );
  await page.unroute(`**/api/v1/notifications/${pending.id}/`);
  await page
    .getByRole('button', { name: /Mark as read: notification from/ })
    .first()
    .click();
  await expect(page.locator('.notification-summary')).toContainText('0 unread');
  await actor.close();
});

for (const width of [375, 768, 1440]) {
  test(`notification preferences persist and suppress new delivery at ${width}px`, async ({
    page,
    browser,
    baseURL,
  }) => {
    const context = await browser.newContext({ baseURL });
    const actor = await context.newPage();
    try {
      await page.setViewportSize({ width, height: 900 });
      await page.emulateMedia({
        reducedMotion: 'reduce',
        colorScheme: width === 768 ? 'light' : 'dark',
      });
      await login(page, 'm3_composer', '/account');
      await login(actor, 'm3_listener', '/account');
      const previous = `Before preference ${width}`;
      await api(actor, 'tracks_comments_create', {
        parameters: { id: track },
        payload: { body: previous },
      });
      const history = await api(page, 'notifications_list');
      const before = history.results.find((row) => row.kind === 'comment');
      expect(before).toBeDefined();
      await api(page, 'me_notification_preferences_partial_update', {
        payload: { social: true },
      });
      await page.reload();
      await login(page, 'm3_composer', '/account');
      const control = page.getByRole('switch', {
        name: 'Social activity',
        checked: true,
      });
      await control.focus();
      await expect(control).toBeFocused();
      await page.keyboard.press('Space');
      await expect(
        page.getByRole('switch', { name: 'Social activity', checked: false }),
      ).toBeVisible();
      expect(
        (
          await new AxeBuilder({ page })
            .include('.notification-preferences')
            .analyze()
        ).violations,
      ).toEqual([]);
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBe(width);
      expect(
        (
          await page
            .getByRole('switch', { name: 'Social activity' })
            .boundingBox()
        ).height,
      ).toBeGreaterThanOrEqual(44);
      await page.getByRole('button', { name: 'Sign out', exact: true }).click();
      await expect(page.getByRole('switch')).toHaveCount(0);
      await login(page, 'm3_composer', '/account');
      await expect(
        page.getByRole('switch', { name: 'Social activity', checked: false }),
      ).toBeVisible();
      await expect(
        actor.getByRole('switch', { name: 'Social activity', checked: true }),
      ).toBeVisible();
      await api(actor, 'tracks_comments_create', {
        parameters: { id: track },
        payload: { body: `After preference ${width}` },
      });
      const after = await api(page, 'notifications_list');
      expect(after.results.map((row) => row.id)).toEqual(
        history.results.map((row) => row.id),
      );
      expect(
        (await api(actor, 'notifications_list')).results.some(
          (row) => row.id === before.id,
        ),
      ).toBe(false);
      await visit(page, '/notifications');
      await expect(page.locator('main')).toContainText(/commented/i);
      await api(page, 'me_notification_preferences_partial_update', {
        payload: { social: true },
      });
    } finally {
      await context.close();
    }
  });
}
