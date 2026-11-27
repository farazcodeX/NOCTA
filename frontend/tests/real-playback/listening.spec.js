import { test, expect } from '@playwright/test';

test('release spotlight recovers from missing artwork and opens the same track in the player', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  const feature = page.getByRole('region', { name: 'Release spotlight' });
  const image = feature.locator('img');
  await expect
    .poll(() =>
      image.evaluateAll((nodes) =>
        nodes.some((node) => node.complete && node.naturalWidth > 0),
      ),
    )
    .toBe(true);
  const title = await feature.getByRole('heading').innerText();
  await feature
    .getByRole('button', { name: 'Play ' + title, exact: true })
    .click();
  const trigger = page.getByRole('button', { name: 'Open now playing' });
  await trigger.focus();
  await trigger.press('Enter');
  const dialog = page.getByRole('dialog', { name: 'Now playing' });
  await expect(
    dialog.getByRole('heading', { name: title, exact: true }),
  ).toBeVisible();
  const audio = page.locator('audio');
  await expect(audio).toHaveCount(1);
  await expect
    .poll(() => audio.evaluate((node) => !node.paused && node.currentTime > 0))
    .toBe(true);
  const source = await audio.getAttribute('src');
  await dialog
    .getByRole('button', { name: 'pause playback', exact: true })
    .click();
  await expect.poll(() => audio.evaluate((node) => node.paused)).toBe(true);
  await dialog
    .getByRole('button', { name: 'play playback', exact: true })
    .click();
  await dialog.getByLabel('Volume', { exact: true }).press('Home');
  await expect.poll(() => audio.evaluate((node) => node.volume)).toBe(0);
  await page.keyboard.press('Escape');
  await expect(trigger).toBeFocused();
  await expect(audio).toHaveAttribute('src', source);
});

test('desktop settings anchor and opaque material remain usable with the sidebar', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto('/');
  const trigger = page.getByRole('button', { name: 'Appearance and settings' });
  await trigger.press('Enter');
  const opaque = page.getByLabel('Reduce transparency');
  await opaque.check();
  const nav = page.getByRole('navigation', { name: 'Main navigation' });
  await expect(nav).toHaveCSS('backdrop-filter', 'none');
  const bounds = await opaque.boundingBox();
  expect(bounds.x).toBeGreaterThan(0);
  expect(bounds.x + bounds.width).toBeLessThanOrEqual(1280);
  await opaque.press('Escape');
  await expect(trigger).toBeFocused();
});
