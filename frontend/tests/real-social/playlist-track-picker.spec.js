import { join } from 'node:path';
import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { api, login, visit } from '../real-creator-studio/helpers';

const midnight = '44444444-4444-4444-8444-000000000001';
const bare = '44444444-4444-4444-8444-000000000004';
const broken = '44444444-4444-4444-8444-000000000005';

test('owner and shared editor add tracks in place, refresh a real conflict and preserve playback', async ({
  page,
  browser,
}, testInfo) => {
  test.setTimeout(75_000);

  const capture = (activePage, name) =>
    activePage.screenshot({
      path: process.env.NOCTA_M43_SCREENSHOTS
        ? join(process.env.NOCTA_M43_SCREENSHOTS, `${name}.png`)
        : testInfo.outputPath(`${name}.png`),
      animations: 'disabled',
    });
  const picker = (activePage) =>
    activePage.getByRole('dialog', { name: 'Add tracks' });
  const trigger = (activePage) =>
    activePage.getByRole('button', { name: 'Add tracks', exact: true });
  const search = (activePage) =>
    picker(activePage).getByRole('searchbox', {
      name: 'Search playable tracks',
    });
  const searchFor = async (activePage, value) => {
    await search(activePage).fill(value);
    await search(activePage).press('Enter');
  };
  const addControl = (activePage, title) =>
    picker(activePage).getByRole('button', {
      name: `Add ${title}`,
      exact: true,
    });
  const checkDialog = async (activePage, width, appearance) => {
    await expect(activePage.locator('html')).toHaveAttribute(
      'data-theme',
      appearance,
    );
    expect(
      await picker(activePage).evaluate((dialog) => ({
        pageFits: document.documentElement.scrollWidth <= innerWidth,
        dialogFits: dialog.scrollWidth <= dialog.clientWidth + 1,
        reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches,
      })),
    ).toEqual({ pageFits: true, dialogFits: true, reducedMotion: true });
    const box = await picker(activePage).boundingBox();
    expect(box.x).toBeGreaterThanOrEqual(0);
    expect(box.x + box.width).toBeLessThanOrEqual(width);
    const axe = await new AxeBuilder({ page: activePage })
      .include('dialog[open]')
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
      .analyze();
    expect(axe.violations).toEqual([]);
  };

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'reduce' });
  await login(page, '/library', 'm3_composer');
  const playlist = await api(page, 'playlists_create', {
    payload: { title: 'After hours rotation', visibility: 'public' },
  });
  const path = `/playlists/${playlist.id}`;
  const parameters = { id: playlist.id };
  const editor = await api(page, 'users_retrieve', {
    parameters: { username: 'm3_listener' },
  });
  await api(page, 'playlists_collaborators_update', {
    parameters,
    payload: { user: editor.id },
  });
  const append = (revision, track) =>
    api(page, 'playlists_items_create', {
      parameters,
      payload: { revision, track },
    });
  await append(playlist.revision, midnight);
  await visit(page, path);
  const originalUrl = page.url();
  await page
    .getByRole('button', { name: 'Add Midnight Run to queue', exact: true })
    .click();
  await page
    .getByRole('button', { name: 'Play Midnight Run', exact: true })
    .first()
    .click();
  const audio = page.locator('audio');
  await expect
    .poll(() => audio.evaluate((node) => !node.paused && node.currentTime > 0))
    .toBe(true);
  const position = await audio.evaluate((node) => node.currentTime);

  await trigger(page).focus();
  await page.keyboard.press('Enter');
  await expect(search(page)).toBeFocused();
  await expect(picker(page).locator('.search-field')).toHaveCSS(
    'outline-style',
    'solid',
  );
  await searchFor(page, 'Midnight Run');
  await expect(
    picker(page).getByText('Already added', { exact: true }),
  ).toBeVisible();
  await expect(addControl(page, 'Midnight Run')).toHaveCount(0);
  const auroraPage = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return (
      url.pathname === '/api/v1/search/' &&
      url.searchParams.get('q') === 'm3 aurora'
    );
  });
  await searchFor(page, 'M3 Aurora');
  const { count } = await (await auroraPage).json();
  expect(count).toBeGreaterThan(12);
  const matching = picker(page).getByRole('list', { name: 'Matching tracks' });
  await expect(matching.getByRole('listitem')).toHaveCount(12);
  await page.keyboard.press('Tab');
  await expect(matching.getByRole('button').first()).toBeFocused();
  await expect(matching.getByRole('button').first()).toHaveCSS(
    'outline-style',
    'solid',
  );
  await checkDialog(page, 1440, 'light');
  await capture(page, 'picker-light-desktop');
  await page.emulateMedia({ colorScheme: 'dark' });
  await checkDialog(page, 1440, 'dark');
  await capture(page, 'picker-dark-desktop');
  await page.emulateMedia({ colorScheme: 'light' });
  await picker(page)
    .getByRole('button', { name: 'Load more matching tracks' })
    .click();
  await expect(matching.getByRole('listitem')).toHaveCount(count);
  await expect(
    picker(page).getByRole('button', { name: 'Load more matching tracks' }),
  ).toHaveCount(0);

  await page.setViewportSize({ width: 768, height: 900 });
  await checkDialog(page, 768, 'light');
  await picker(page).evaluate((dialog) => (dialog.scrollTop = 0));
  await capture(page, 'picker-light-tablet');
  await searchFor(page, 'Private studio notes');
  await expect(picker(page).getByText('No matching tracks yet')).toBeVisible();
  await searchFor(page, 'Bare horizons');
  await addControl(page, 'Bare horizons').click();
  await expect(picker(page).getByRole('status')).toContainText(
    'Added Bare horizons to this playlist.',
  );
  await expect(
    picker(page).getByText('Already added', { exact: true }),
  ).toBeVisible();
  await capture(page, 'picker-added');
  await page.keyboard.press('Escape');
  await expect(picker(page)).toBeHidden();
  await expect(trigger(page)).toBeFocused();
  await expect(page.getByRole('link', { name: /Bare horizons/ })).toBeVisible();
  await expect(page).toHaveURL(originalUrl);
  await expect
    .poll(() =>
      audio.evaluate(
        (node, start) => !node.paused && node.currentTime > start,
        position,
      ),
    )
    .toBe(true);
  await page.getByRole('button', { name: 'Open queue' }).click();
  await expect(
    page
      .getByRole('dialog', { name: 'Queue' })
      .getByText('Midnight Run', { exact: true }),
  ).toBeVisible();
  await page.keyboard.press('Escape');

  const mobile = await browser.newContext({
    baseURL: new URL(originalUrl).origin,
    viewport: { width: 375, height: 900 },
    colorScheme: 'dark',
    reducedMotion: 'reduce',
  });
  try {
    const shared = await mobile.newPage();
    await login(shared, path, 'm3_listener');
    const revisions = [];
    shared.on('request', (request) => {
      if (
        request.method() === 'POST' &&
        new URL(request.url()).pathname ===
          `/api/v1/playlists/${playlist.id}/items/`
      )
        revisions.push(request.postDataJSON().revision);
    });
    await trigger(shared).click();
    await searchFor(shared, 'Guest session');
    await expect(addControl(shared, 'Guest session')).toBeVisible();
    await checkDialog(shared, 375, 'dark');
    await capture(shared, 'picker-dark-mobile');
    await shared.emulateMedia({ colorScheme: 'light' });
    await checkDialog(shared, 375, 'light');
    await capture(shared, 'picker-light-mobile');
    await shared.emulateMedia({ colorScheme: 'dark' });
    const before = await api(page, 'playlists_retrieve', { parameters });
    await append(before.revision, broken);
    await addControl(shared, 'Guest session').click();
    await expect(picker(shared).getByRole('alert')).toContainText(
      'playlist changed while the picker was open',
    );
    expect(revisions).toEqual([before.revision]);
    await capture(shared, 'picker-conflict');
    await addControl(shared, 'Guest session').click();
    await expect(picker(shared).getByRole('status')).toContainText(
      'Added Guest session to this playlist.',
    );
    expect(revisions).toEqual([before.revision, before.revision + 1]);
    await shared.keyboard.press('Escape');
    await expect(picker(shared)).toBeHidden();
    await expect(trigger(shared)).toBeFocused();
    await expect(
      shared.getByRole('link', { name: /Broken cover study/ }),
    ).toBeVisible();
    await expect(
      shared.getByRole('link', { name: /Guest session/ }),
    ).toBeVisible();
    await expect(shared).toHaveURL(originalUrl);
    expect(
      (await api(shared, 'playlists_retrieve', { parameters })).tracks,
    ).toEqual([midnight, bare, broken, expect.any(String)]);

    await api(page, 'playlists_collaborators_destroy', {
      parameters,
      payload: { user: editor.id },
    });
    await login(shared, path, 'm3_listener');
    expect(
      (await api(shared, 'playlists_retrieve', { parameters })).can_edit_items,
    ).toBe(false);
    await expect(
      shared.getByRole('heading', { name: playlist.title }),
    ).toBeVisible();
    await expect(trigger(shared)).toHaveCount(0);
  } finally {
    await mobile.close();
  }

  const classic = await api(page, 'playlists_create', {
    payload: { title: 'Classic add flow', visibility: 'private' },
  });
  await page
    .getByRole('navigation', { name: 'Main navigation' })
    .getByRole('link', { name: 'Search', exact: true })
    .click();
  const global = page.getByRole('searchbox');
  await global.fill('Midnight Run');
  await global.press('Enter');
  await page
    .getByRole('link', { name: /Midnight Run/ })
    .first()
    .click();
  await page
    .getByRole('button', { name: 'Add to playlist: Midnight Run', exact: true })
    .click();
  const classicPicker = page.getByRole('dialog', { name: 'Add to playlist' });
  await classicPicker
    .getByRole('button', { name: classic.title, exact: true })
    .click();
  await expect(classicPicker.getByRole('status')).toContainText(
    'Added to playlist.',
  );
  expect(
    (await api(page, 'playlists_retrieve', { parameters: { id: classic.id } }))
      .tracks,
  ).toEqual([midnight]);
});
