import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readdir, readFile } from 'node:fs/promises';

test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({
      json: { count: 0, next: null, previous: null, results: [] },
    }),
  );
});

const sizes = [
  [1440, 1114],
  [1280, 900],
  [1024, 900],
  [768, 1024],
  [393, 852],
  [375, 812],
];
for (const [width, height] of sizes) {
  test(`review the live and approved-design shells at ${width}px`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize({ width, height });
    const errors = [];
    const apiCalls = [];
    page.on('pageerror', (error) => errors.push(error.message));
    page.on('request', (request) => {
      if (request.url().includes('/api/v1/')) apiCalls.push(request.url());
    });
    await page.goto('/');
    await expect(page.getByText('No trending now yet')).toBeVisible();
    await expect(
      page.getByRole('navigation', {
        name: width < 768 ? 'Mobile navigation' : 'Desktop navigation',
      }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      ),
    ).toBe(0);
    const audit = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
      .analyze();
    expect(audit.violations).toEqual([]);
    await page.screenshot({
      path: testInfo.outputPath(`live-${width}.png`),
      fullPage: true,
    });
    expect(apiCalls.length).toBeGreaterThan(0);
    apiCalls.length = 0;
    await page.goto('/design-review');
    await expect(page.getByRole('note')).toContainText('Design samples');
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      ),
    ).toBe(0);
    await page.screenshot({
      path: testInfo.outputPath(`approved-${width}.png`),
      fullPage: true,
    });
    expect(errors).toEqual([]);
    expect(apiCalls).toEqual([]);
  });
}

test('modal, drawer and sheet have deterministic focus and dismissal', async ({
  page,
}) => {
  await page.goto('/style-guide');
  const trigger = page.getByRole('button', { name: 'Open modal' });
  await trigger.click();
  const modal = page.getByRole('dialog', { name: 'Modal foundation' });
  await expect(modal).toBeVisible();
  await expect(page.getByLabel('Close Modal foundation')).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(modal.getByRole('button', { name: 'Done' })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Close Modal foundation')).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(modal).not.toBeVisible();
  await expect(trigger).toBeFocused();
  await page.getByRole('button', { name: 'Open drawer' }).click();
  await expect(
    page.getByRole('dialog', { name: 'Drawer foundation' }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Done' }).click();
  await page.setViewportSize({ width: 393, height: 852 });
  await page.getByRole('button', { name: 'Open sheet' }).click();
  const sheet = page.getByRole('dialog', { name: 'Sheet foundation' });
  await expect(sheet).toBeVisible();
  const handle = await page.locator('.sheet-handle').boundingBox();
  if (!handle) throw new Error('Missing sheet handle');
  await page.mouse.move(
    handle.x + handle.width / 2,
    handle.y + handle.height / 2,
  );
  await page.mouse.down();
  await page.mouse.move(
    handle.x + handle.width / 2,
    handle.y + handle.height / 2 + 90,
  );
  await page.mouse.up();
  await expect(sheet).not.toBeVisible();
});

test('component keyboard behavior and accessible material fallbacks', async ({
  page,
}) => {
  await page.goto('/style-guide');
  await page.getByRole('tab', { name: 'All', exact: true }).focus();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('tabpanel')).toHaveText('Music sample styles');
  await page.getByRole('button', { name: 'Sample actions' }).click();
  await page.keyboard.press('Enter');
  await expect(
    page.getByRole('status').filter({ hasText: 'Menu action selected' }),
  ).toBeVisible();
  await page.getByLabel('Dismiss notice').click();
  await page.getByLabel('Use opaque materials').check();
  expect(
    await page
      .locator('.material-demo .material')
      .evaluate((node) => getComputedStyle(node).backdropFilter),
  ).toBe('none');
  await page.getByLabel('Use opaque materials').uncheck();
  await page.emulateMedia({ contrast: 'more', reducedMotion: 'reduce' });
  expect(
    await page
      .locator('.material-demo .material')
      .evaluate((node) => getComputedStyle(node).backdropFilter),
  ).toBe('none');
  expect(
    await page
      .locator('.placeholder')
      .evaluate((node) => getComputedStyle(node).animationName),
  ).toBe('none');
  const audit = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
    .analyze();
  expect(audit.violations).toEqual([]);
});

test('enlarged mobile text preserves navigation, player separation and safe areas', async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 393, height: 852 });
  await page.goto('/');
  await page.keyboard.press('Tab');
  await expect(
    page.getByRole('link', { name: 'Skip to content' }),
  ).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('main')).toBeFocused();
  await page.evaluate(() => {
    document.documentElement.style.fontSize = '200%';
    document.documentElement.style.setProperty('--inset-bottom', '34px');
  });
  await expect
    .poll(() =>
      page.evaluate(() => {
        const nav = document
          .querySelector('.mobile-tabs')
          .getBoundingClientRect();
        const player = document
          .querySelector('.transport-bar')
          .getBoundingClientRect();
        return (
          document.documentElement.scrollWidth === innerWidth &&
          player.bottom < nav.top
        );
      }),
    )
    .toBe(true);
  await page.screenshot({
    path: testInfo.outputPath('live-enlarged.png'),
    fullPage: true,
  });
});

test('unknown routes recover and production ships no design samples', async ({
  page,
}) => {
  const assets = await readdir('dist/assets');
  const code = (
    await Promise.all(
      assets
        .filter((name) => name.endsWith('.js'))
        .map((name) => readFile(`dist/assets/${name}`, 'utf8')),
    )
  ).join('');
  for (const sample of [
    'Neon Streets',
    'Late Night Drive',
    'Artist One',
    'Daily Mix 1',
  ])
    expect(code).not.toContain(sample);
  await page.goto('/not-built');
  await expect(page.getByText('Page not found')).toBeVisible();
  await page.getByRole('link', { name: 'Back to home' }).click();
  await expect(page).toHaveURL('http://127.0.0.1:5173/');
  await page.goto('http://127.0.0.1:4173/');
  await expect(page.getByText('No trending now yet')).toBeVisible();
  for (const route of ['design-review', 'style-guide']) {
    await page.goto(`http://127.0.0.1:4173/${route}`);
    await expect(page.getByText('Page not found')).toBeVisible();
  }
});
