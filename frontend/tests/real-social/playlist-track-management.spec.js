import { join } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import { api, login, visit } from '../real-creator-studio/helpers';

const [midnight, bare, broken] = [1, 4, 5].map(
  (suffix) => `44444444-4444-4444-8444-${String(suffix).padStart(12, '0')}`,
);
const midnightTitle = 'Midnight Run';
const bareTitle = 'Bare horizons';
const brokenTitle = 'Broken cover study';

test('manages playlist order and membership without changing the live queue', async ({
  page,
  browser,
}, testInfo) => {
  test.setTimeout(75_000);
  const headings = (active) => active.locator('.library-tracks .track-text h3');
  const feedback = (active) =>
    active.getByRole('region', { name: 'Tracks' }).getByRole('status');
  const move = (active, title, direction) =>
    active.getByRole('button', {
      name: `Move ${title} ${direction}`,
      exact: true,
    });
  const remove = (active, title) =>
    active.getByRole('button', {
      name: `Remove ${title} from playlist`,
      exact: true,
    });
  const confirmation = (active) =>
    active.getByRole('dialog', { name: 'Remove track from playlist?' });
  const capture = async (active, name) => {
    await active.screenshot({
      path: process.env.NOCTA_M44_SCREENSHOTS
        ? join(process.env.NOCTA_M44_SCREENSHOTS, `${name}.png`)
        : testInfo.outputPath(`${name}.png`),
      animations: 'disabled',
    });
  };
  const checkLayout = async (active, appearance, target = 'main') => {
    await expect(active.locator('html')).toHaveAttribute(
      'data-theme',
      appearance,
    );
    expect(
      await active.evaluate(() => ({
        pageFits: document.documentElement.scrollWidth <= innerWidth,
        dialogFits: [...document.querySelectorAll('dialog[open]')].every(
          (dialog) => dialog.scrollWidth <= dialog.clientWidth + 1,
        ),
        reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches,
      })),
    ).toEqual({ pageFits: true, dialogFits: true, reducedMotion: true });
    const audit = await new AxeBuilder({ page: active })
      .include(target)
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
      .analyze();
    expect(audit.violations).toEqual([]);
  };

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'reduce' });
  await login(page, '/library', 'm3_composer');
  const playlist = await api(page, 'playlists_create', {
    payload: { title: 'After hours edits', visibility: 'public' },
  });
  const parameters = { id: playlist.id };
  const path = `/playlists/${playlist.id}`;
  const detail = () => api(page, 'playlists_retrieve', { parameters });
  const append = (revision, track) =>
    api(page, 'playlists_items_create', {
      parameters,
      payload: { revision, track },
    });
  for (const track of [midnight, bare, broken])
    await append((await detail()).revision, track);

  await visit(page, path);
  await expect(headings(page)).toHaveText([
    midnightTitle,
    bareTitle,
    brokenTitle,
  ]);
  await expect(move(page, midnightTitle, 'up')).toBeDisabled();
  await expect(move(page, brokenTitle, 'down')).toBeDisabled();
  const firstMove = move(page, midnightTitle, 'down');
  await firstMove.focus();
  await page.keyboard.press('Enter');
  await expect(headings(page)).toHaveText([
    bareTitle,
    midnightTitle,
    brokenTitle,
  ]);
  await expect(feedback(page)).toContainText(
    'Midnight Run moved to position 2.',
  );
  await expect(firstMove).toBeFocused();
  await checkLayout(page, 'light');
  await capture(page, 'playlist-order-desktop-light');

  await page.reload();
  await expect(headings(page)).toHaveText([
    bareTitle,
    midnightTitle,
    brokenTitle,
  ]);
  await expect
    .poll(async () => (await detail()).tracks)
    .toEqual([bare, midnight, broken]);
  await login(page, path, 'm3_composer');

  await page
    .getByRole('button', { name: 'Play Midnight Run', exact: true })
    .first()
    .click();
  const audio = page.locator('audio');
  await expect
    .poll(() => audio.evaluate((node) => !node.paused && node.currentTime > 0))
    .toBe(true);
  await page
    .getByRole('button', { name: 'Add Bare horizons to queue', exact: true })
    .click();
  const position = await audio.evaluate((node) => {
    node.dataset.editPlaybackEvents = '';
    for (const event of ['pause', 'seeking', 'emptied'])
      node.addEventListener(event, () => {
        node.dataset.editPlaybackEvents += event + ' ';
      });
    return node.currentTime;
  });
  await move(page, brokenTitle, 'up').click();
  await expect(headings(page)).toHaveText([
    bareTitle,
    brokenTitle,
    midnightTitle,
  ]);

  await page.setViewportSize({ width: 768, height: 900 });
  await checkLayout(page, 'light');
  await capture(page, 'playlist-order-tablet-light');
  const playingRemoval = remove(page, midnightTitle);
  await playingRemoval.focus();
  await page.keyboard.press('Enter');
  await expect(confirmation(page)).toBeVisible();
  await expect(confirmation(page)).toContainText(
    'The track stays in the catalog.',
  );
  await checkLayout(page, 'light', 'dialog[open]');
  await capture(page, 'playlist-remove-tablet-light');
  await page.keyboard.press('Escape');
  await expect(confirmation(page)).toBeHidden();
  await expect(playingRemoval).toBeFocused();
  await expect(headings(page)).toHaveText([
    bareTitle,
    brokenTitle,
    midnightTitle,
  ]);

  await playingRemoval.click();
  await confirmation(page)
    .getByRole('button', { name: 'Remove track', exact: true })
    .click();
  await expect(confirmation(page)).toBeHidden();
  await expect(
    page.getByRole('heading', { name: 'Tracks', exact: true }),
  ).toBeFocused();
  await expect(headings(page)).toHaveText([bareTitle, brokenTitle]);

  await remove(page, bareTitle).click();
  await confirmation(page)
    .getByRole('button', { name: 'Remove track', exact: true })
    .click();
  await expect(headings(page)).toHaveText([brokenTitle]);
  await expect(feedback(page)).toContainText(
    'Bare horizons removed from playlist.',
  );
  await expect
    .poll(() =>
      audio.evaluate(
        (node, start) => !node.paused && node.currentTime > start,
        position,
      ),
    )
    .toBe(true);
  await expect(audio).toHaveAttribute('data-edit-playback-events', '');
  await expect(
    page
      .getByRole('complementary', { name: 'Music player' })
      .getByRole('heading', { name: midnightTitle }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Open queue' }).click();
  const queue = page.getByRole('dialog', { name: 'Queue' });
  await expect(queue.getByRole('listitem')).toHaveText([
    /Midnight Run/,
    /Bare horizons/,
  ]);
  await page.keyboard.press('Escape');
  await expect(queue).toBeHidden();
  expect(
    (await api(page, 'tracks_retrieve', { parameters: { id: bare } })).id,
  ).toBe(bare);
  expect(
    (await api(page, 'tracks_retrieve', { parameters: { id: midnight } })).id,
  ).toBe(midnight);

  await append((await detail()).revision, bare);
  const member = await api(page, 'users_retrieve', {
    parameters: { username: 'm3_listener' },
  });
  const mobile = await browser.newContext({
    baseURL: new URL(page.url()).origin,
    viewport: { width: 375, height: 900 },
    colorScheme: 'dark',
    reducedMotion: 'reduce',
  });
  try {
    const shared = await mobile.newPage();
    await login(shared, path, 'm3_listener');
    await expect(headings(shared)).toHaveText([brokenTitle, bareTitle]);
    await expect(move(shared, bareTitle, 'up')).toHaveCount(0);
    await expect(remove(shared, bareTitle)).toHaveCount(0);
    await expect(
      shared.getByRole('button', { name: 'Add tracks', exact: true }),
    ).toHaveCount(0);
    await api(page, 'playlists_collaborators_update', {
      parameters,
      payload: { user: member.id },
    });
    await login(shared, path, 'm3_listener');
    await expect(move(shared, bareTitle, 'up')).toBeEnabled();
    await checkLayout(shared, 'dark');
    await capture(shared, 'playlist-order-mobile-dark');

    const revisions = [];
    shared.on('request', (request) => {
      if (
        request.method() === 'PATCH' &&
        new URL(request.url()).pathname ===
          `/api/v1/playlists/${playlist.id}/items/`
      )
        revisions.push(request.postDataJSON().revision);
    });
    const stale = (await detail()).revision;
    await append(stale, midnight);
    await move(shared, bareTitle, 'up').click();
    await expect(shared.getByRole('alert')).toContainText(
      'This playlist changed elsewhere',
    );
    await expect(headings(shared)).toHaveText([
      brokenTitle,
      bareTitle,
      midnightTitle,
    ]);
    expect(revisions).toEqual([stale]);
    await move(shared, bareTitle, 'up').click();
    await expect(headings(shared)).toHaveText([
      bareTitle,
      brokenTitle,
      midnightTitle,
    ]);
    expect(revisions).toEqual([stale, stale + 1]);

    await shared.emulateMedia({ colorScheme: 'light' });
    await remove(shared, brokenTitle).click();
    await checkLayout(shared, 'light', 'dialog[open]');
    await capture(shared, 'playlist-remove-mobile-light');
    await confirmation(shared)
      .getByRole('button', { name: 'Remove track', exact: true })
      .click();
    await expect(headings(shared)).toHaveText([bareTitle, midnightTitle]);
    await expect(
      shared.getByRole('heading', { name: 'Tracks', exact: true }),
    ).toBeFocused();
    expect((await detail()).tracks).toEqual([bare, midnight]);
  } finally {
    await mobile.close();
  }
});

test('shared editor waits for displayed rows to catch up with the polled revision', async ({
  page,
  browser,
}, testInfo) => {
  test.setTimeout(110_000);
  await login(page, '/library', 'm3_composer');
  const playlist = await api(page, 'playlists_create', {
    payload: { title: 'Shared editor polling', visibility: 'public' },
  });
  const parameters = { id: playlist.id };
  const path = `/playlists/${playlist.id}`;
  const detailPath = `/api/v1/playlists/${playlist.id}/`;
  const itemsPath = `${detailPath}items/`;
  for (const [index, track] of [midnight, bare, broken].entries()) {
    await api(page, 'playlists_items_create', {
      parameters,
      payload: { revision: playlist.revision + index, track },
    });
  }
  const member = await api(page, 'users_retrieve', {
    parameters: { username: 'm3_listener' },
  });
  await api(page, 'playlists_collaborators_update', {
    parameters,
    payload: { user: member.id },
  });

  const context = await browser.newContext({
    baseURL: new URL(page.url()).origin,
    viewport: { width: 1440, height: 900 },
    colorScheme: 'dark',
    reducedMotion: 'reduce',
  });
  try {
    const editor = await context.newPage();
    await login(editor, path, 'm3_listener');
    const titles = editor.locator('.library-tracks .track-text h3');
    const button = (name) => editor.getByRole('button', { name, exact: true });
    const up = button('Move Midnight Run up');
    const down = button('Move Midnight Run down');
    await expect(titles).toHaveText([midnightTitle, bareTitle, brokenTitle]);
    await expect(up).toBeDisabled();
    const old = await api(editor, 'playlists_retrieve', { parameters });

    await button('Play Midnight Run').first().click();
    const audio = editor.locator('audio');
    await expect
      .poll(() =>
        audio.evaluate((node) => !node.paused && node.currentTime > 0),
      )
      .toBe(true);
    await button('Add Bare horizons to queue').click();
    const initialAudio = await audio.evaluate((node) => {
      node.dataset.pollPlaybackEvents = '';
      for (const event of ['pause', 'seeking', 'emptied'])
        node.addEventListener(event, () => {
          node.dataset.pollPlaybackEvents += event + ' ';
        });
      return { position: node.currentTime, src: node.currentSrc };
    });

    const writes = [];
    editor.on('request', (request) => {
      if (
        new URL(request.url()).pathname === itemsPath &&
        request.method() !== 'GET'
      )
        writes.push(request.postDataJSON());
    });
    let releaseRows;
    const rowBarrier = new Promise((resolve) => {
      releaseRows = resolve;
    });
    const itemsUrl = (url) => url.pathname === itemsPath;
    const delayRows = async (route) => {
      if (route.request().method() !== 'GET') return route.continue();
      await rowBarrier;
      return route.continue();
    };
    await editor.route(itemsUrl, delayRows);

    const latest = await api(page, 'playlists_items_partial_update', {
      parameters,
      payload: { revision: old.revision, track: broken, position: 0 },
    });
    expect(latest.revision).toBe(old.revision + 1);
    const poll = await editor.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === detailPath &&
        response.request().method() === 'GET',
      { timeout: 43_000 },
    );
    expect((await poll.json()).revision).toBe(latest.revision);
    const tracks = editor.getByRole('region', { name: 'Tracks' });
    await expect(tracks.getByRole('status')).toContainText('Refreshing tracks');
    await expect(titles).toHaveText([midnightTitle, bareTitle, brokenTitle]);
    await expect(up).toBeDisabled();
    await expect(down).toBeDisabled();
    await down.focus();
    await down.evaluate((control) => control.click());
    expect(writes).toEqual([]);

    const audit = await new AxeBuilder({ page: editor })
      .include('main')
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
      .analyze();
    expect(audit.violations).toEqual([]);
    await editor.screenshot({
      path: process.env.NOCTA_M44_SCREENSHOTS
        ? join(
            process.env.NOCTA_M44_SCREENSHOTS,
            'playlist-refreshing-dark.png',
          )
        : testInfo.outputPath('playlist-refreshing-dark.png'),
      animations: 'disabled',
    });

    releaseRows();
    await expect(titles).toHaveText([brokenTitle, midnightTitle, bareTitle]);
    await expect(down).toBeEnabled();
    await expect(down).toBeFocused();
    await editor.unroute(itemsUrl, delayRows);
    expect(writes).toEqual([]);

    // Deliver the actual earlier detail payload on the next poll.
    await editor.route(
      (url) => url.pathname === detailPath,
      (route) => route.fulfill({ json: old }),
      { times: 1 },
    );
    const stale = await editor.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === detailPath &&
        response.request().method() === 'GET',
      { timeout: 43_000 },
    );
    expect((await stale.json()).revision).toBe(old.revision);
    await expect(titles).toHaveText([brokenTitle, midnightTitle, bareTitle]);

    const write = editor.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === itemsPath &&
        response.request().method() === 'PATCH',
    );
    await down.click();
    expect((await write).status()).toBe(200);
    await expect(titles).toHaveText([brokenTitle, bareTitle, midnightTitle]);
    expect(writes).toEqual([
      { revision: latest.revision, track: midnight, position: 2 },
    ]);
    expect(
      (await api(page, 'playlists_retrieve', { parameters })).tracks,
    ).toEqual([broken, bare, midnight]);

    await expect
      .poll(() =>
        audio.evaluate(
          (node, initial) =>
            !node.paused &&
            node.currentSrc === initial.src &&
            node.currentTime > initial.position,
          initialAudio,
        ),
      )
      .toBe(true);
    await expect(audio).toHaveAttribute('data-poll-playback-events', '');
    await button('Open queue').click();
    const queue = editor.getByRole('dialog', { name: 'Queue' });
    await expect(queue.getByRole('listitem')).toHaveText([
      /Midnight Run/,
      /Bare horizons/,
    ]);
  } finally {
    await context.close();
  }
});
