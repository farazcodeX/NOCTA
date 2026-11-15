import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

function luminance(color) {
  const channels = color
    .match(/[\d.]+/g)
    .slice(0, 3)
    .map(Number)
    .map((v) => {
      const s = v / 255;
      return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    });
  return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722;
}
function ratio(a, b) {
  const values = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (values[0] + 0.05) / (values[1] + 0.05);
}
test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({
      json: { count: 0, next: null, previous: null, results: [] },
    }),
  );
});
for (const theme of ['light', 'dark']) {
  for (const contrast of ['no-preference', 'more']) {
    test(`${theme} ${contrast}: computed contrast and accessible controls`, async ({
      page,
    }, testInfo) => {
      await page.emulateMedia({
        colorScheme: theme,
        contrast,
        reducedMotion: 'reduce',
      });
      await page.goto('/auth/sign-in');
      await page
        .getByRole('button', { name: 'Appearance and settings' })
        .click();
      const measurements = await page.evaluate(() => {
        const root = getComputedStyle(document.documentElement);
        const token = (name) => {
          const probe = document.createElement('span');
          probe.style.color = `var(--${name})`;
          document.body.append(probe);
          const value = getComputedStyle(probe).color;
          probe.remove();
          return value;
        };
        const input = document.querySelector('.auth-form input');
        const css = getComputedStyle(input);
        return {
          ink: token('ink'),
          secondary: token('ink-secondary'),
          muted: token('ink-muted'),
          canvas: token('canvas'),
          soft: token('panel-soft'),
          line: token('line'),
          primary: { fill: token('control-fill'), ink: token('control-ink') },
          input: {
            border: css.borderTopColor,
            background: css.backgroundColor,
          },
          blur: getComputedStyle(document.querySelector('.floating-nav'))
            .backdropFilter,
          lensBlur: getComputedStyle(
            document.querySelector('.glass-switch-lens'),
          ).backdropFilter,
          theme: root.colorScheme,
        };
      });
      const ratios = {
        text: ratio(measurements.ink, measurements.canvas),
        secondary: ratio(measurements.secondary, measurements.canvas),
        metadata: ratio(measurements.muted, measurements.soft),
        inputInside: ratio(
          measurements.input.border,
          measurements.input.background,
        ),
        inputOutside: ratio(measurements.input.border, measurements.canvas),
        primary: ratio(measurements.primary.ink, measurements.primary.fill),
      };
      for (const key of ['text', 'secondary', 'metadata', 'primary'])
        expect(ratios[key], key).toBeGreaterThanOrEqual(4.5);
      for (const key of ['inputInside', 'inputOutside'])
        expect(ratios[key], key).toBeGreaterThanOrEqual(3);
      if (contrast === 'more') {
        // Regression: these equalities fail under the previous light selector specificity.
        expect(measurements.secondary).toBe(measurements.ink);
        expect(measurements.muted).toBe(measurements.ink);
        expect(measurements.blur).toBe('none');
        expect(measurements.lensBlur).toBe('none');
        expect(
          ratio(measurements.line, measurements.soft),
        ).toBeGreaterThanOrEqual(3);
      } else expect(measurements.secondary).not.toBe(measurements.ink);
      expect(
        (
          await new AxeBuilder({ page })
            .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
            .analyze()
        ).violations,
      ).toEqual([]);
      await testInfo.attach('computed-contrast', {
        body: JSON.stringify(
          { theme, contrast, measurements, ratios },
          null,
          2,
        ),
        contentType: 'application/json',
      });
      await page.screenshot({
        path: testInfo.outputPath(`${theme}-${contrast}.png`),
      });
      await page.keyboard.press('Escape');
      await expect(
        page.getByRole('button', { name: 'Appearance and settings' }),
      ).toBeFocused();
      const home = page
        .getByRole('navigation', { name: 'Main navigation' })
        .getByRole('link', { name: 'Home', exact: true });
      await home.focus();
      expect(
        await home.evaluate((el) => getComputedStyle(el).outlineWidth),
      ).toBe('2px');
    });
  }
  for (const width of [375, 393, 768, 1024, 1280, 1440]) {
    test(`${theme} navigation and player at ${width}px with enlarged text`, async ({
      page,
    }, testInfo) => {
      await page.setViewportSize({ width, height: 960 });
      await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
      await page.goto('/');
      for (const scale of ['100%', '200%']) {
        await page.evaluate((size) => {
          document.documentElement.style.fontSize = size;
        }, scale);
        expect(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
          scale,
        ).toBe(true);
        const nav = await page.locator('.floating-nav').boundingBox();
        const content = await page.locator('main').boundingBox();
        const player = await page.locator('.transport-bar').boundingBox();
        expect(nav.y + nav.height).toBeLessThan(content.y);
        expect(nav.y + nav.height).toBeLessThan(player.y);
        await page.screenshot({
          path: testInfo.outputPath(`${theme}-${width}-${scale}.png`),
        });
        for (const control of await page
          .locator('.transport-bar button:visible')
          .all()) {
          const bounds = await control.boundingBox();
          expect(bounds.x, `player control at ${scale}`).toBeGreaterThanOrEqual(
            0,
          );
          expect(
            bounds.x + bounds.width,
            `player control at ${scale}`,
          ).toBeLessThanOrEqual(width);
        }
        for (const link of await page.locator('.floating-nav a').all()) {
          const box = await link.boundingBox();
          expect(box.width).toBeGreaterThanOrEqual(44);
          expect(box.height).toBeGreaterThanOrEqual(44);
        }
      }
      await page
        .getByRole('button', { name: 'Appearance and settings' })
        .click();
      const toggle = page.getByRole('button', {
        name: 'Light / Dark appearance',
        exact: true,
      });
      await expect(toggle).toBeInViewport();
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
    });
  }
}
test('forced colors preserves focus and opaque materials', async ({ page }) => {
  await page.emulateMedia({ forcedColors: 'active', reducedMotion: 'reduce' });
  await page.goto('/');
  await page.keyboard.press('Tab');
  await expect(
    page.getByRole('link', { name: 'Skip to content' }),
  ).toBeFocused();
  await page.getByRole('button', { name: 'Appearance and settings' }).click();
  const toggle = page.getByRole('button', {
    name: 'Light / Dark appearance',
    exact: true,
  });
  await toggle.focus();
  await page.keyboard.press('Space');
  expect(
    await page
      .locator('.glass-switch-lens')
      .evaluate((el) => getComputedStyle(el).backdropFilter),
  ).toBe('none');
  expect(
    await page
      .locator('.floating-nav')
      .evaluate((el) => getComputedStyle(el).backdropFilter),
  ).toBe('none');
  expect(
    await toggle.evaluate((el) => getComputedStyle(el).outlineStyle),
  ).not.toBe('none');
});
test('OS transparency preference works independently of the manual toggle', async ({
  page,
}) => {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setEmulatedMedia', {
    features: [{ name: 'prefers-reduced-transparency', value: 'reduce' }],
  });
  await page.goto('/');
  test.skip(
    !(await page.evaluate(
      () => matchMedia('(prefers-reduced-transparency: reduce)').matches,
    )),
    'Browser does not emulate reduced transparency',
  );
  await page.getByRole('button', { name: 'Appearance and settings' }).click();
  await expect(
    page.getByLabel('Reduce transparency', { exact: true }),
  ).not.toBeChecked();
  for (const selector of [
    '.floating-nav',
    '.appearance-panel',
    '.glass-switch-lens',
  ])
    expect(
      await page
        .locator(selector)
        .evaluate((el) => getComputedStyle(el).backdropFilter),
    ).toBe('none');
});

for (const theme of ['light', 'dark']) {
  test(`${theme} increased contrast menus, statuses and modal keyboard flow`, async ({
    page,
  }) => {
    await page.emulateMedia({
      colorScheme: theme,
      contrast: 'more',
      reducedMotion: 'reduce',
    });
    await page.goto('/style-guide');
    await page.getByRole('button', { name: 'Sample actions' }).click();
    await expect(page.getByRole('menuitem').first()).toBeFocused();
    await page.keyboard.press('End');
    await expect(page.getByRole('menuitem').last()).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(
      page.getByRole('button', { name: 'Sample actions' }),
    ).toBeFocused();
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    const trigger = page.getByRole('button', { name: 'Open modal' });
    await trigger.click();
    await expect(page.getByLabel('Close Modal foundation')).toBeFocused();
    await page.keyboard.press('Shift+Tab');
    await expect(
      page.getByRole('dialog').getByRole('button', { name: 'Done' }),
    ).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(trigger).toBeFocused();
  });
}
