import { expect, test } from '@playwright/test';

const password = process.env.NOCTA_STAGING_TEST_PASSWORD;
const audioFixture = process.env.NOCTA_STAGING_TEST_WAV;

async function login(page, username) {
  await page.goto('/auth/sign-in');
  await page.getByLabel('Username', { exact: true }).fill(username);
  await page.getByLabel('Password', { exact: true }).fill(password);
  const response = page.waitForResponse(
    (result) =>
      result.url().endsWith('/api/v1/auth/login/') && result.status() === 200,
  );
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  const { access } = await (await response).json();
  await expect(
    page.getByRole('heading', { name: `Welcome, ${username}.` }),
  ).toBeVisible();
  return { Authorization: `Bearer ${access}` };
}

for (const viewport of [
  { width: 1440, height: 900 },
  { width: 375, height: 812 },
]) {
  test(`production SPA direct navigation and refresh at ${viewport.width}px`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize(viewport);
    const errors = [];
    const failedRequests = [];
    page.on('pageerror', (error) => errors.push(error.message));
    page.on('console', (message) => {
      if (message.type() === 'error') errors.push(message.text());
    });
    page.on('requestfailed', (request) => {
      if (request.failure()?.errorText !== 'net::ERR_ABORTED')
        failedRequests.push(new URL(request.url()).pathname);
    });
    page.on('response', (response) => {
      if (response.status() >= 400)
        failedRequests.push(new URL(response.url()).pathname);
    });
    const dataResponse = page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === '/api/v1/search/' && response.ok(),
    );
    expect((await page.goto('/search?q=staging')).status()).toBe(200);
    await dataResponse;
    await expect(
      page.getByRole('link', { name: 'staging_owner' }),
    ).toBeVisible();
    await expect(
      page.getByRole('heading', { name: 'Search NOCTA', exact: true }),
    ).toBeVisible();
    expect((await page.reload()).status()).toBe(200);
    await expect(
      page.getByRole('heading', { name: 'Search NOCTA', exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole('link', { name: 'staging_owner' }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.screenshot({ path: testInfo.outputPath('search.png') });
    expect(errors).toEqual([]);
    expect(failedRequests).toEqual([]);
  });
}

test('real registration, authenticated Studio upload and second-account privacy', async ({
  page,
  browser,
}) => {
  await page.goto('/studio/tracks');
  await expect(page).toHaveURL(/\/auth\/sign-in/);
  await page.goto('/auth/register');
  await page.getByLabel('Username', { exact: true }).fill('staging_new');
  await page
    .getByLabel('Email', { exact: true })
    .fill('staging_new@example.test');
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByLabel('Confirm password', { exact: true }).fill(password);
  const registration = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/auth/register/'),
  );
  await page.getByRole('button', { name: 'Create account' }).click();
  expect((await registration).status()).toBe(201);
  await expect(page).toHaveURL(/\/auth\/verify/);
  await page
    .getByLabel('Email for verification')
    .fill('staging_new@example.test');
  const verification = page.waitForResponse((response) =>
    response.url().endsWith('/api/v1/auth/verification/resend/'),
  );
  await page.getByRole('button', { name: 'Send verification email' }).click();
  expect((await verification).status()).toBe(202);

  const owner = await login(page, 'staging_owner');
  await page.getByRole('link', { name: 'Creator Studio', exact: true }).click();
  await page
    .getByRole('navigation', { name: 'Creator Studio' })
    .getByRole('link', { name: 'Upload a track', exact: true })
    .click();
  await page
    .getByLabel('Track title', { exact: true })
    .fill('M45 private audio');
  await page.getByRole('button', { name: 'Create private draft' }).click();
  await expect(
    page.getByRole('heading', { name: 'M45 private audio' }),
  ).toBeVisible();
  const track = new URL(page.url()).pathname.split('/').at(-1);
  await page
    .getByLabel('Audio file', { exact: true })
    .setInputFiles(audioFixture);
  await page.getByRole('button', { name: 'Upload audio', exact: true }).click();
  await expect(
    page.getByText('Queued for processing', { exact: true }),
  ).toBeVisible();

  await page
    .getByRole('navigation', { name: 'Main navigation' })
    .getByRole('link', { name: 'Library', exact: true })
    .click();
  await page
    .getByRole('button', { name: 'Create playlist', exact: true })
    .click();
  const dialog = page.getByRole('dialog', { name: 'Create playlist' });
  await dialog.getByLabel('Title').fill('M45 private playlist');
  const playlistCreated = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/playlists/') &&
      response.request().method() === 'POST',
  );
  await dialog
    .getByRole('button', { name: 'Create playlist', exact: true })
    .click();
  const playlist = await playlistCreated;
  expect(playlist.status()).toBe(201);
  const { id } = await playlist.json();
  await expect(
    page.getByRole('heading', { name: 'M45 private playlist' }),
  ).toBeVisible();

  const persisted = await page.request.get(`/api/v1/playlists/${id}/`, {
    headers: owner,
  });
  expect(persisted.status()).toBe(200);
  expect((await persisted.json()).visibility).toBe('private');

  const isolated = await browser.newContext();
  try {
    const viewer = await isolated.newPage();
    const headers = await login(viewer, 'staging_viewer');
    for (const [path, data] of [
      [`/api/v1/tracks/${track}/`, { title: 'Unauthorized title' }],
      [`/api/v1/playlists/${id}/`, { title: 'Unauthorized title' }],
    ]) {
      expect((await viewer.request.get(path, { headers })).status()).toBe(404);
      expect(
        (await viewer.request.patch(path, { headers, data })).status(),
      ).toBe(404);
      expect((await viewer.request.get(path)).status()).toBe(404);
    }
    const stream = await viewer.request.get(`/api/v1/tracks/${track}/stream/`, {
      headers,
    });
    expect(stream.status()).toBe(404);
  } finally {
    await isolated.close();
  }
});
