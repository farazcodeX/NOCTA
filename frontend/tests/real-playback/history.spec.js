import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

const midnight = 'Midnight Run';
const aurora = 'M3 Aurora 14';
const completion = /\/playback-sessions\/.*\/recently-played\//;

async function login(page, username) {
  await page.goto('/auth/sign-in?returnTo=/library');
  await page.getByLabel('Username', { exact: true }).fill(username);
  await page
    .getByLabel('Password', { exact: true })
    .fill('Night-music-4829!long');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(/\/library$/);
  await expect(
    page.getByRole('heading', { name: 'Library', exact: true }),
  ).toBeVisible();
}

async function findTrack(page, title) {
  await page
    .getByRole('navigation', { name: 'Main navigation' })
    .getByRole('link', { name: 'Search' })
    .click();
  const input = page.getByRole('searchbox');
  await input.fill(title);
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  return page.getByRole('button', { name: 'Play ' + title, exact: true });
}

async function library(page) {
  await page
    .getByRole('navigation', { name: 'Main navigation' })
    .getByRole('link', { name: 'Library' })
    .click();
  return page.getByRole('region', { name: 'Recently Played' });
}

test('M25 history records real progress, reorders, queues, removes, clears and isolates accounts', async ({
  page,
}) => {
  test.setTimeout(90000);
  page.setDefaultTimeout(15000);
  await login(page, 'm3_listener');
  const initial = page.getByRole('region', { name: 'Recently Played' });
  await initial
    .getByRole('button', { name: 'Clear listening history' })
    .click();
  await page
    .getByRole('dialog')
    .getByRole('button', { name: 'Clear history', exact: true })
    .click();
  await expect(
    initial.getByText('Tracks you listen to will appear here.'),
  ).toBeVisible();
  for (const title of [midnight, aurora, midnight]) {
    const play = await findTrack(page, title);
    const stored = page.waitForResponse(
      (response) =>
        completion.test(response.url()) &&
        response.request().method() === 'POST',
    );
    await play.click();
    const section = await library(page);
    expect((await stored).status()).toBe(204);
    await expect(section.locator('.library-track').first()).toContainText(
      title,
    );
  }
  const section = page.getByRole('region', { name: 'Recently Played' });
  await expect(section.locator('.library-track')).toHaveCount(2);
  const source = await page.locator('audio').getAttribute('src');
  await section.getByRole('button', { name: `Add ${aurora} to queue` }).click();
  await expect(page.locator('audio')).toHaveAttribute('src', source);
  await section.getByRole('link', { name: new RegExp(aurora) }).click();
  await page.getByRole('link', { name: 'Back to library' }).click();
  for (const [width, height] of [
    [1920, 1080],
    [1600, 900],
    [1440, 900],
    [1280, 800],
    [768, 1024],
    [390, 844],
    [375, 812],
  ]) {
    await page.setViewportSize({ width, height });
    await page.emulateMedia({
      reducedMotion: 'reduce',
      colorScheme: width === 768 ? 'light' : 'dark',
    });
    await section.evaluate((node) => node.scrollIntoView({ block: 'start' }));
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    expect(
      (
        await new AxeBuilder({ page })
          .include('main')
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
          .analyze()
      ).violations,
    ).toEqual([]);
    if (process.env.NOCTA_HISTORY_CAPTURES && [1440, 375].includes(width)) {
      await page.screenshot({
        path: `${process.env.NOCTA_HISTORY_CAPTURES}/${width}-history.png`,
      });
    }
  }
  await section
    .getByRole('button', { name: `Remove ${aurora} from history` })
    .click();
  await expect(section.getByText('Track removed from history.')).toBeVisible();
  await section
    .getByRole('button', { name: 'Clear listening history' })
    .click();
  const dialog = page.getByRole('dialog', { name: 'Clear listening history?' });
  await expect(dialog).toBeVisible();
  if (process.env.NOCTA_HISTORY_CAPTURES) {
    await page.screenshot({
      path: `${process.env.NOCTA_HISTORY_CAPTURES}/375-confirm.png`,
    });
  }
  await page.keyboard.press('Escape');
  await expect(
    section.getByRole('button', { name: 'Clear listening history' }),
  ).toBeFocused();
  await section
    .getByRole('button', { name: 'Clear listening history' })
    .click();
  await dialog
    .getByRole('button', { name: 'Clear history', exact: true })
    .click();
  await expect(
    section.getByText('Tracks you listen to will appear here.'),
  ).toBeVisible();
  await expect(page.locator('audio')).toHaveAttribute('src', source);
  await section.evaluate((node) => node.scrollIntoView({ block: 'start' }));
  if (process.env.NOCTA_HISTORY_CAPTURES) {
    await page.screenshot({
      path: `${process.env.NOCTA_HISTORY_CAPTURES}/375-empty.png`,
    });
  }
  const play = await findTrack(page, aurora);
  const stored = page.waitForResponse(
    (response) =>
      completion.test(response.url()) && response.request().method() === 'POST',
  );
  await play.click();
  expect((await stored).status()).toBe(204);
  await (
    await library(page)
  )
    .getByRole('link', { name: new RegExp(aurora) })
    .waitFor();
  await page
    .getByRole('navigation', { name: 'Main navigation' })
    .getByRole('link', { name: 'Account' })
    .click();
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await login(page, 'm3_composer');
  await expect(
    section.getByText('Tracks you listen to will appear here.'),
  ).toBeVisible();
});

test('M25 anonymous playback and failed history writes leave audio independent', async ({
  page,
}) => {
  await page.goto('/search');
  let writes = 0;
  await page.route(completion, (route) => {
    writes++;
    return route.fulfill({ status: 503, json: { detail: 'Unavailable' } });
  });
  await (await findTrack(page, midnight)).click();
  const audio = page.locator('audio');
  await expect
    .poll(() => audio.evaluate((node) => node.currentTime), { timeout: 10000 })
    .toBeGreaterThan(5.5);
  expect(writes).toBe(0);
  await login(page, 'm3_composer');
  const media = '**/api/v1/tracks/*/stream/**';
  await page.route(media, (route) => route.fulfill({ status: 503 }));
  await (await findTrack(page, midnight)).click();
  await expect(
    page.getByRole('button', { name: 'Retry playback' }),
  ).toBeVisible();
  expect(writes).toBe(0);
  await page.unroute(media);
  await page.getByRole('button', { name: 'Retry playback' }).click();
  await expect
    .poll(() => audio.evaluate((node) => node.currentTime), { timeout: 15000 })
    .toBeGreaterThan(7);
  await (
    await library(page)
  )
    .getByText('Tracks you listen to will appear here.')
    .waitFor();
  expect(writes).toBe(1);
  expect(await audio.evaluate((node) => node.paused)).toBe(false);
});
