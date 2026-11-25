import { test, expect } from '@playwright/test';

test('M23 Search keeps playback through Track Detail and new queries', async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/search?q=midnight');
  const row = page.getByRole('region', { name: 'Search results' });
  const title = 'Midnight Run';
  await row.getByRole('button', { name: 'Play ' + title, exact: true }).click();
  const audio = page.locator('audio');
  await expect
    .poll(() => audio.evaluate((el) => !el.paused && el.currentTime > 0))
    .toBe(true);
  const source = await audio.getAttribute('src');
  await row.getByRole('link', { name: /Midnight Run/ }).click();
  await page.getByRole('link', { name: 'Back to search' }).click();
  const input = page.getByRole('searchbox', { name: 'Search catalog' });
  await expect(input).toHaveValue('midnight');
  let resume;
  const gate = new Promise((resolve) => {
    resume = resolve;
  });
  await page.route('**/api/v1/search/**', async (route) => {
    await gate;
    await route.continue();
  });
  await input.fill('absentzzzzzzzz');
  await expect(
    page.getByLabel('Loading Results', { exact: true }).first(),
  ).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('loading.png') });
  resume();
  await expect(page.getByText('No results yet')).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('empty.png') });
  await expect(audio).toHaveAttribute('src', source);
  await expect.poll(() => audio.evaluate((el) => !el.paused)).toBe(true);
});
