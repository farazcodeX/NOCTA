import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { mkdir } from 'node:fs/promises';

const evidence = 'docs/screenshots/global-redesign';
test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({
      json: { count: 0, next: null, previous: null, results: [] },
    }),
  );
});
for (const theme of ['dark', 'light']) {
  for (const width of [375, 393, 768, 1024, 1440]) {
    test(`${theme} theme, navigation and appearance at ${width}px`, async ({
      page,
    }) => {
      await mkdir(evidence, { recursive: true });
      await page.setViewportSize({ width, height: width < 768 ? 852 : 960 });
      await page.emulateMedia({ colorScheme: theme });
      await page.goto('/');
      await expect(page.getByText('No trending now yet')).toBeVisible();
      expect(await page.locator('html').getAttribute('data-theme')).toBe(theme);
      const geometry = await page.evaluate(() => {
        const nav = document
          .querySelector('.floating-nav')
          .getBoundingClientRect();
        const content = document.querySelector('main').getBoundingClientRect();
        return {
          overflow: document.documentElement.scrollWidth > innerWidth,
          clear: nav.bottom < content.top,
          centered: Math.abs((nav.left + nav.right) / 2 - innerWidth / 2) < 2,
        };
      });
      expect(geometry).toEqual({
        overflow: false,
        clear: true,
        centered: true,
      });
      await page.screenshot({
        path: `${evidence}/home-${theme}-${width}.png`,
        fullPage: true,
      });
      await page
        .getByRole('button', { name: 'Appearance and settings' })
        .click();
      await expect(
        page.getByRole('region', { name: 'Appearance settings' }),
      ).toBeVisible();
      const audit = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
        .analyze();
      expect(audit.violations).toEqual([]);
      await page.screenshot({
        path: `${evidence}/appearance-${theme}-${width}.png`,
      });
      await page.getByLabel('Reduce transparency', { exact: true }).check();
      expect(
        await page
          .locator('.floating-nav')
          .evaluate((el) => getComputedStyle(el).backdropFilter),
      ).toBe('none');
      await page.keyboard.press('Escape');
      await expect(
        page.getByRole('button', { name: 'Appearance and settings' }),
      ).toBeFocused();
      await page.emulateMedia({ reducedMotion: 'reduce' });
      expect(
        await page
          .locator('main > div')
          .evaluate((el) => getComputedStyle(el).animationName),
      ).toBe('none');
    });
  }
  test(`${theme} global routes and forms`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: theme });
    await page.setViewportSize({ width: 1440, height: 960 });
    for (const route of [
      'discover',
      'search',
      'auth/sign-in',
      'auth/register',
      'auth/verify',
      'auth/forgot-password',
      'auth/reset-password',
      'account',
      'track/unavailable',
      'not-found',
    ]) {
      await page.goto(`/${route}`);
      await expect(
        page.getByRole('navigation', { name: 'Main navigation' }),
      ).toBeVisible();
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth > innerWidth,
        ),
      ).toBe(false);
      const audit = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
        .analyze();
      expect(audit.violations, route).toEqual([]);
      await page.screenshot({
        path: `${evidence}/${route.replaceAll('/', '-')}-${theme}-1440.png`,
        fullPage: true,
      });
    }
  });
}
test('appearance persists, follows system changes, and navigation stays reachable at 200% text', async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.setViewportSize({ width: 393, height: 852 });
  await page.goto('/');
  await page.getByRole('button', { name: 'Appearance and settings' }).click();
  await page.getByLabel('Appearance', { exact: true }).selectOption('light');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.getByRole('button', { name: 'Appearance and settings' }).click();
  await page.getByLabel('Appearance', { exact: true }).selectOption('system');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.keyboard.press('Escape');
  await page.emulateMedia({ colorScheme: 'light' });
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.evaluate(() => {
    document.documentElement.style.fontSize = '200%';
  });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth > innerWidth,
    ),
  ).toBe(false);
  for (const name of ['Home', 'Discover', 'Search', 'Sign in']) {
    await expect(
      page.getByRole('navigation').getByRole('link', { name, exact: true }),
    ).toBeInViewport();
  }
});

test('reference lens switch responds to keyboard, persists appearance and reduces motion', async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/');
  await page.getByRole('button', { name: 'Appearance and settings' }).click();
  const toggle = page.getByRole('button', {
    name: 'Light / Dark appearance',
    exact: true,
  });
  await expect(toggle).toHaveAttribute('aria-pressed', 'false');
  await toggle.focus();
  await page.keyboard.press('Space');
  await expect(toggle).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.getByRole('button', { name: 'Appearance and settings' }).click();
  await page.emulateMedia({ reducedMotion: 'reduce' });
  expect(
    await page
      .locator('.glass-switch-lens')
      .evaluate((el) => getComputedStyle(el).transitionDuration),
  ).toBe('0s');
  await page.getByLabel('Reduce transparency', { exact: true }).check();
  expect(
    await page
      .locator('.glass-switch-lens')
      .evaluate((el) => getComputedStyle(el).backdropFilter),
  ).toBe('none');
});
