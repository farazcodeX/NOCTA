import { readFile, readdir } from 'node:fs/promises';
import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

for (const viewport of [
  { width: 1440, height: 1114, name: 'desktop' },
  { width: 768, height: 1024, name: 'tablet' },
  { width: 393, height: 852, name: 'iphone' },
  { width: 320, height: 740, name: 'compact' },
  { width: 844, height: 390, name: 'landscape' },
]) {
  test(`shell and approved design preview at ${viewport.name}`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    const failures: string[] = [];
    page.on('pageerror', (error) => failures.push(error.message));
    const apiRequests: string[] = [];
    page.on('request', (request) => {
      if (request.url().includes('/api/v1/')) apiRequests.push(request.url());
    });
    await page.goto('/');
    await expect(page.getByText('A home for your sound.')).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await expect(
      page.getByRole('navigation', {
        name: viewport.width < 768 ? 'Mobile primary' : 'Primary',
        exact: true,
      }),
    ).toBeVisible();
    const audit = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
      .analyze();
    expect(audit.violations).toEqual([]);
    await page.screenshot({
      path: `docs/verification/shell-${viewport.name}.png`,
      fullPage: true,
    });
    await page.goto('/design-preview');
    await expect(
      page.getByText('Design preview · Approved sample content · No audio'),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.screenshot({
      path: `docs/verification/preview-${viewport.name}.png`,
      fullPage: true,
    });
    expect(failures).toEqual([]);
    expect(apiRequests).toEqual([]);
  });
}

test('modal focus containment, Escape, restoration and sheet dismissal', async ({
  page,
}) => {
  await page.goto('/design-system');
  const trigger = page.getByRole('button', { name: 'Open modal', exact: true });
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'Modal foundation' });
  await expect(dialog).toBeVisible();
  await expect(
    page.getByRole('button', { name: 'Close Modal foundation' }),
  ).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(dialog.getByRole('button', { name: 'Done' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(dialog).not.toBeVisible();
  await expect(trigger).toBeFocused();
  await page.getByRole('button', { name: 'Open drawer', exact: true }).click();
  await expect(
    page.getByRole('dialog', { name: 'Drawer foundation' }),
  ).toBeVisible();
  await page.getByLabel('Close Drawer foundation').click();
  await page.getByRole('button', { name: 'Open bottom sheet' }).click();
  await expect(
    page.getByRole('dialog', { name: 'Sheet foundation' }),
  ).toBeVisible();
  const handle = page.locator('.overlay--sheet .sheet-grabber');
  const bounds = await handle.boundingBox();
  if (!bounds) throw new Error('No sheet handle');
  await page.mouse.move(
    bounds.x + bounds.width / 2,
    bounds.y + bounds.height / 2,
  );
  await page.mouse.down();
  await page.mouse.move(
    bounds.x + bounds.width / 2,
    bounds.y + bounds.height / 2 + 90,
  );
  await page.mouse.up();
  await expect(
    page.getByRole('dialog', { name: 'Sheet foundation' }),
  ).not.toBeVisible();
});

test('glass fallbacks, keyboard tabs, sample menus and notifications', async ({
  page,
}) => {
  await page.goto('/design-system');
  await page.getByRole('tab', { name: 'All', exact: true }).focus();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('tabpanel')).toHaveText('Music styles selected');
  await page.getByRole('button', { name: 'Sample menu' }).click();
  await page.keyboard.press('Enter');
  await expect(
    page.getByRole('status').filter({ hasText: 'Menu selection confirmed' }),
  ).toBeVisible();
  await page.getByLabel('Dismiss notification').click();
  await page.getByLabel('Use opaque surfaces').check();
  expect(
    await page
      .locator('.material-control')
      .evaluate((node) => getComputedStyle(node).backdropFilter),
  ).toBe('none');
  await page.getByLabel('Use opaque surfaces').uncheck();
  await page.emulateMedia({ reducedMotion: 'reduce', contrast: 'more' });
  expect(
    await page
      .locator('.material-control')
      .evaluate((node) => getComputedStyle(node).backdropFilter),
  ).toBe('none');
  expect(
    await page
      .locator('.skeleton')
      .evaluate((node) => getComputedStyle(node).animationName),
  ).toBe('none');
  const audit = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
    .analyze();
  expect(audit.violations).toEqual([]);
});

test('text enlargement, keyboard skip link and fallback navigation', async ({
  page,
}) => {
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
  });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await expect
    .poll(async () =>
      page.evaluate(() => {
        const nav = document
          .querySelector('.mobile-navigation')!
          .getBoundingClientRect();
        const player = document
          .querySelector('.player-dock')!
          .getBoundingClientRect();
        return player.bottom < nav.top;
      }),
    )
    .toBe(true);
  await expect(page.getByText('Your music, in one place')).toBeVisible();
  await page.goto('/unknown-page');
  await expect(page.getByText('Page not found')).toBeVisible();
  await page.getByRole('link', { name: 'Back to home' }).click();
  await expect(page).toHaveURL('http://127.0.0.1:5173/');
});

test('production build excludes sample routes, data and assets', async ({
  page,
}) => {
  const assets = await readdir('dist/assets');
  expect(assets.some((name) => /preview|foundation/.test(name))).toBe(false);
  const scripts = (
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
    expect(scripts).not.toContain(sample);
  await page.goto('http://127.0.0.1:4173/');
  await expect(page.getByText('A home for your sound.')).toBeVisible();
  await page.goto('http://127.0.0.1:4173/design-preview');
  await expect(page.getByText('Page not found')).toBeVisible();
  await page.goto('http://127.0.0.1:4173/design-system');
  await expect(page.getByText('Page not found')).toBeVisible();
});

test('mobile safe-area spacing keeps floating controls clear', async ({
  page,
}) => {
  await page.setViewportSize({ width: 393, height: 852 });
  await page.goto('/');
  await page.evaluate(() => {
    document.documentElement.style.setProperty('--safe-bottom', '34px');
  });
  const nav = page.getByRole('navigation', { name: 'Mobile primary' });
  await expect
    .poll(async () =>
      nav.evaluate((node) =>
        Math.round(innerHeight - node.getBoundingClientRect().bottom),
      ),
    )
    .toBe(46);
  expect(
    await page
      .locator('.player-dock')
      .evaluate(
        (node) =>
          node.getBoundingClientRect().bottom <
          document.querySelector('.mobile-navigation')!.getBoundingClientRect()
            .top,
      ),
  ).toBe(true);
});
