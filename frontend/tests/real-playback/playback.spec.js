import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
const id = '44444444-4444-4444-8444-000000000001';
const path = `/track/${id}`;
async function login(page, username = 'm3_listener', destination = path) {
  await page.goto(`/auth/sign-in?returnTo=${encodeURIComponent(destination)}`);
  await page.getByLabel('Username', { exact: true }).fill(username);
  await page
    .getByLabel('Password', { exact: true })
    .fill('Night-music-4829!long');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(new RegExp(destination + '$'));
}
async function started(page) {
  await expect
    .poll(() =>
      page
        .locator('audio')
        .evaluate((audio) => !audio.paused && audio.currentTime > 0),
    )
    .toBe(true);
}
test('real anonymous Range playback, seek waveform, queue controls and navigation', async ({
  page,
}) => {
  await page.goto(path);
  const response = page.waitForResponse(
    (response) =>
      response.url().includes('/stream/') && response.status() === 206,
  );
  await page
    .getByRole('button', { name: 'Play Midnight Run', exact: true })
    .click();
  await response;
  await started(page);
  await expect(page.getByLabel('Seek waveform')).toBeVisible();
  await page.getByLabel('Seek waveform').fill('12');
  await expect
    .poll(() => page.locator('audio').evaluate((audio) => audio.currentTime))
    .toBeGreaterThan(11);
  await page
    .getByRole('button', { name: /^At 0:/ })
    .first()
    .click();
  await expect
    .poll(() => page.locator('audio').evaluate((audio) => audio.currentTime))
    .toBeGreaterThan(31);
  await page
    .getByRole('button', { name: 'Open queue', exact: true })
    .first()
    .click();
  const dialog = page.getByRole('dialog', { name: 'Queue' });
  await expect(dialog).toBeVisible();
  await dialog.getByRole('button', { name: 'Shuffle', exact: true }).click();
  await expect(
    dialog.getByRole('button', { name: 'Shuffle', exact: true }),
  ).toHaveAttribute('aria-pressed', 'true');
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await page.getByRole('button', { name: 'Close Queue' }).click();
  await page.getByRole('link', { name: 'Home', exact: true }).click();
  await expect(page.locator('audio')).toHaveCount(1);
  await started(page);
});
test('real session ticket, private owner authorization, logout clears media and queue', async ({
  page,
}) => {
  await login(
    page,
    'm3_composer',
    '/track/44444444-4444-4444-8444-000000000002',
  );
  const ticket = page.waitForResponse(
    (response) =>
      response.url().endsWith('/playback-ticket/') && response.status() === 200,
  );
  await page
    .getByRole('button', { name: 'Play Private studio notes', exact: true })
    .click();
  await ticket;
  await started(page);
  const source = await page.locator('audio').getAttribute('src');
  const renewed = page.waitForResponse(
    (response) =>
      response.url().endsWith('/playback-ticket/') && response.status() === 200,
  );
  const renewalResponse = await renewed;
  expect(typeof renewalResponse.request().postDataJSON()?.ticket).toBe(
    'string',
  );
  await started(page);
  expect(await page.locator('audio').getAttribute('src')).toBe(source);
  expect(
    await page
      .locator('audio')
      .evaluate((audio) => new URL(audio.src).searchParams.has('ticket')),
  ).toBe(true);
  const stored = await page.evaluate(() =>
    localStorage.getItem('nocta-playback'),
  );
  expect(stored).not.toMatch(/ticket|access|refresh/);
  await page.getByRole('link', { name: 'Account', exact: true }).click();
  await page.getByRole('button', { name: /sign out/i }).click();
  await expect(page.locator('audio')).not.toHaveAttribute('src');
  expect(await page.locator('audio').evaluate((audio) => audio.paused)).toBe(
    true,
  );
});
for (const width of [375, 393, 768, 1024, 1440]) {
  test(`playback controls at ${width}px are accessible`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize({ width, height: 960 });
    await page.goto(path);
    await page
      .getByRole('button', { name: 'Play Midnight Run', exact: true })
      .click();
    await started(page);
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    await page.screenshot({
      path: testInfo.outputPath(`playback-${width}.png`),
    });
    await page
      .getByRole('button', { name: 'Open queue', exact: true })
      .first()
      .click();
    await expect(page.getByRole('dialog', { name: 'Queue' })).toBeVisible();
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  });
}

test('offline start has a safe error and recovers through explicit retry', async ({
  page,
  context,
}) => {
  await page.goto(path);
  await expect(
    page.getByRole('heading', { level: 1, name: 'Midnight Run' }),
  ).toBeVisible();
  await context.setOffline(true);
  await page
    .getByRole('button', { name: 'Play Midnight Run', exact: true })
    .click();
  const player = page.getByRole('complementary', { name: 'Music player' });
  await expect(player.getByRole('alert')).toContainText('Playback unavailable');
  await context.setOffline(false);
  await player
    .getByRole('button', { name: 'Retry playback', exact: true })
    .click();
  await started(page);
});

test('queue add, reorder, remove and clear preserve only track IDs', async ({
  page,
}) => {
  await page.goto(path);
  await page
    .getByRole('button', { name: 'Add Midnight Run to queue', exact: true })
    .click();
  await page.goto('/track/44444444-4444-4444-8444-000000000004');
  await page
    .getByRole('button', { name: 'Add Bare horizons to queue', exact: true })
    .click();
  await page
    .getByRole('button', { name: 'Open queue', exact: true })
    .first()
    .click();
  const queue = page.getByRole('dialog', { name: 'Queue' });
  await expect(queue.locator('li')).toHaveCount(2);
  await queue
    .getByRole('button', { name: 'Move Bare horizons up', exact: true })
    .click();
  await expect(queue.locator('li').first()).toContainText('Bare horizons');
  await queue
    .getByRole('button', { name: 'Remove Bare horizons', exact: true })
    .click();
  await expect(queue.locator('li')).toHaveCount(1);
  await queue.getByRole('button', { name: 'Clear queue', exact: true }).click();
  await expect(queue.getByText('Your queue is empty.')).toBeVisible();
});

test('signed-in related track starts once and keeps playing across detail navigation', async ({
  page,
}) => {
  const tickets = [];
  page.on('request', (request) => {
    if (request.url().endsWith('/playback-ticket/')) tickets.push(request);
  });
  await login(page);
  const related = page.getByRole('region', { name: 'Related music' });
  const title = 'Broken cover study';
  const row = related.getByRole('listitem').filter({ hasText: title });
  await row.getByRole('button', { name: `Add ${title} to queue` }).click();
  expect(tickets).toHaveLength(0);
  await row.getByRole('button', { name: `Play ${title}` }).click();
  await started(page);
  await expect(
    row.getByRole('button', { name: `Pause ${title}` }),
  ).toHaveAttribute('aria-pressed', 'true');
  const audio = page.locator('audio');
  const source = await audio.getAttribute('src');
  await row.getByRole('link').click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(title);
  await expect(audio).toHaveCount(1);
  await expect(audio).toHaveAttribute('src', source);
  await started(page);
  expect(
    tickets.filter((request) => !request.postDataJSON()?.ticket),
  ).toHaveLength(1);
});

test('playing audio and queue survive deferred Library navigation and history', async ({
  page,
}) => {
  await login(page);
  await page
    .getByRole('button', { name: 'Play Midnight Run', exact: true })
    .click();
  await started(page);
  const source = await page.locator('audio').getAttribute('src');
  await page.getByRole('link', { name: 'Library', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Library', exact: true }),
  ).toBeVisible();
  await expect(page.locator('audio')).toHaveAttribute('src', source);
  await page.getByRole('button', { name: 'Open queue', exact: true }).click();
  await expect(
    page
      .getByRole('dialog', { name: 'Queue' })
      .getByText('Midnight Run', { exact: true }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Close Queue' }).click();
  await page.goBack();
  await expect(
    page.getByRole('heading', { name: 'Midnight Run', exact: true, level: 1 }),
  ).toBeVisible();
  await started(page);
});
