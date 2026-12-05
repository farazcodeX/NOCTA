import { expect, test } from '@playwright/test';

const password = process.env.NOCTA_STAGING_TEST_PASSWORD;
const audioFixture = process.env.NOCTA_STAGING_TEST_WAV;

async function login(page, username, destination = '/account') {
  await page.goto(`/auth/sign-in?returnTo=${encodeURIComponent(destination)}`);
  await page.getByLabel('Username', { exact: true }).fill(username);
  await page.getByLabel('Password', { exact: true }).fill(password);
  const response = page.waitForResponse(
    (result) =>
      result.url().endsWith('/api/v1/auth/login/') && result.status() === 200,
  );
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  const { access } = await (await response).json();
  await expect(page).toHaveURL(new URL(destination, page.url()).href);
  if (destination === '/account')
    await expect(
      page.getByRole('heading', { name: `Welcome, ${username}.` }),
    ).toBeVisible();
  return { Authorization: `Bearer ${access}` };
}

async function createPrivatePlaylist(page, title) {
  await page
    .getByRole('navigation', { name: 'Main navigation' })
    .getByRole('link', { name: 'Library', exact: true })
    .click();
  await page
    .getByRole('button', { name: 'Create playlist', exact: true })
    .click();
  const dialog = page.getByRole('dialog', { name: 'Create playlist' });
  await dialog.getByLabel('Title').fill(title);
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
  await expect(page.getByRole('heading', { name: title })).toBeVisible();

  return id;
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
      page.getByRole('link', { name: 'staging_owner', exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole('heading', { name: 'Search NOCTA', exact: true }),
    ).toBeVisible();
    expect((await page.reload()).status()).toBe(200);
    await expect(
      page.getByRole('heading', { name: 'Search NOCTA', exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole('link', { name: 'staging_owner', exact: true }),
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

  await expect(
    page.getByRole('button', { name: 'Publish track', exact: true }),
  ).toBeDisabled();
  await page.getByLabel('Genre', { exact: true }).fill('ambient');
  await page
    .getByRole('button', { name: 'Save metadata', exact: true })
    .click();
  await expect(
    page.getByText('Metadata saved.', { exact: true }),
  ).toBeVisible();
  const savedTrack = await page.request.get(`/api/v1/tracks/${track}/`, {
    headers: owner,
  });
  expect(await savedTrack.json()).toMatchObject({
    genre: 'ambient',
    status: 'draft',
    visibility: 'private',
  });

  const id = await createPrivatePlaylist(page, 'M45 private playlist');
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

const preparedPrivate = '46464646-4646-4646-8464-000000000003';
const preparedPublic = '46464646-4646-4646-8464-000000000001';

for (const width of [1440, 375]) {
  test(`prepared private audio plays and seeks through TLS at ${width}px`, async ({
    page,
    browser,
  }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    await login(page, 'staging_owner', `/track/${preparedPrivate}`);
    const ticket = page.waitForResponse(
      (response) =>
        response.url().endsWith('/playback-ticket/') &&
        response.status() === 200,
    );
    const range = page.waitForResponse(
      (response) =>
        response.url().includes(`/tracks/${preparedPrivate}/stream/`) &&
        response.status() === 206,
    );
    await page
      .getByRole('button', {
        name: 'Play Staging prepared private',
        exact: true,
      })
      .click();
    await ticket;
    const delivery = await range;
    expect(delivery.headers()['content-range']).toMatch(/^bytes /);
    expect(delivery.headers()['cache-control']).toContain('no-store');
    expect(delivery.headers()['x-accel-redirect']).toBeUndefined();
    const audio = page.locator('audio');
    await expect
      .poll(() =>
        audio.evaluate((node) => !node.paused && node.currentTime > 0),
      )
      .toBe(true);
    await page.getByLabel('Seek waveform').fill('12');
    await expect
      .poll(() => audio.evaluate((node) => node.currentTime))
      .toBeGreaterThan(11);
    await page.screenshot({
      path: testInfo.outputPath('prepared-playback.png'),
    });

    const separate = await browser.newContext();
    try {
      const viewer = await separate.newPage();
      const bearer = await login(viewer, 'staging_viewer');
      expect(
        (
          await viewer.request.post(
            `/api/v1/tracks/${preparedPrivate}/playback-ticket/`,
            { headers: bearer },
          )
        ).status(),
      ).toBe(404);
      expect(
        (
          await viewer.request.get(
            `/api/v1/tracks/${preparedPrivate}/stream/`,
            {
              headers: { ...bearer, Range: 'bytes=0-63' },
            },
          )
        ).status(),
      ).toBe(404);
      expect(
        (
          await viewer.request.get(`/api/v1/tracks/${preparedPublic}/stream/`, {
            headers: { Range: 'bytes=0-63' },
          })
        ).status(),
      ).toBe(206);
      expect(
        (
          await viewer.request.get('/_protected/playback/staging-prepared.mp3')
        ).status(),
      ).toBe(404);
    } finally {
      await separate.close();
    }
  });
}

test('private playlist metadata and prepared-track edits persist across a new sign-in', async ({
  page,
}) => {
  await login(page, 'staging_owner');
  const id = await createPrivatePlaylist(page, 'Staging playlist draft');
  await page
    .getByRole('button', { name: 'Edit playlist', exact: true })
    .click();
  const edit = page.getByRole('dialog', { name: 'Edit playlist' });
  await edit.getByLabel('Title').fill('Staging order');
  await edit.getByRole('button', { name: 'Save changes', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Staging order', exact: true }),
  ).toBeVisible();

  await page.getByRole('button', { name: 'Add tracks', exact: true }).click();
  const picker = page.getByRole('dialog', { name: 'Add tracks' });
  const search = picker.getByRole('searchbox', {
    name: 'Search playable tracks',
  });
  await search.fill('Staging prepared');
  await search.press('Enter');
  for (const title of ['Staging prepared one', 'Staging prepared two']) {
    await picker
      .getByRole('button', { name: `Add ${title}`, exact: true })
      .click();
    await expect(
      picker.getByText(`Added ${title} to this playlist.`),
    ).toBeVisible();
  }
  await page.keyboard.press('Escape');
  const rows = page.locator('.library-tracks .track-text h3');
  await expect(rows).toHaveText([
    'Staging prepared one',
    'Staging prepared two',
  ]);
  await page
    .getByRole('button', { name: 'Move Staging prepared two up', exact: true })
    .click();
  await expect(rows).toHaveText([
    'Staging prepared two',
    'Staging prepared one',
  ]);

  await page.reload();
  await login(page, 'staging_owner', `/playlists/${id}`);
  await expect(
    page.getByRole('heading', { name: 'Staging order', exact: true }),
  ).toBeVisible();
  await expect(rows).toHaveText([
    'Staging prepared two',
    'Staging prepared one',
  ]);
  await page
    .getByRole('button', {
      name: 'Remove Staging prepared two from playlist',
      exact: true,
    })
    .click();
  await page
    .getByRole('dialog', { name: 'Remove track from playlist?' })
    .getByRole('button', { name: 'Remove track', exact: true })
    .click();
  await expect(rows).toHaveText(['Staging prepared one']);
  await login(page, 'staging_owner', `/playlists/${id}`);
  await expect(rows).toHaveText(['Staging prepared one']);
});

test('Studio shows a rejected transfer and deletes the private draft', async ({
  page,
}) => {
  const owner = await login(page, 'staging_owner', '/studio/new');
  await page
    .getByLabel('Track title', { exact: true })
    .fill('Staging rejected draft');
  await page.getByRole('button', { name: 'Create private draft' }).click();
  await expect(
    page.getByRole('heading', { name: 'Staging rejected draft' }),
  ).toBeVisible();
  const id = new URL(page.url()).pathname.split('/').at(-1);
  await page.getByLabel('Audio file', { exact: true }).setInputFiles({
    name: 'unsupported.wav',
    mimeType: 'audio/wav',
    buffer: Buffer.from('This fixture has an invalid audio signature.'),
  });
  const rejected = page.waitForResponse(
    (response) =>
      response.url().endsWith('/content/') &&
      response.request().method() === 'PUT',
  );
  await page.getByRole('button', { name: 'Upload audio', exact: true }).click();
  expect((await rejected).status()).toBe(400);
  await expect(
    page.getByRole('alert').filter({ hasText: 'Invalid or incomplete upload' }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Refresh upload status' }).click();
  await expect(
    page.getByText('Upload cancelled', { exact: true }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Delete track', exact: true }).click();
  await page
    .getByRole('dialog', { name: 'Delete track' })
    .getByRole('button', { name: 'Confirm delete', exact: true })
    .click();
  await expect(page).toHaveURL(/\/studio\/tracks$/);
  expect(
    (
      await page.request.get(`/api/v1/tracks/${id}/`, { headers: owner })
    ).status(),
  ).toBe(404);
});
