import { test, expect } from '@playwright/test';

const channels = (value) => value.match(/[\d.]+/g).map(Number);
const composite = (foreground, background) =>
  foreground
    .slice(0, 3)
    .map(
      (value, i) =>
        value * (foreground[3] ?? 1) +
        background[i] * (1 - (foreground[3] ?? 1)),
    );
const luminance = (color) =>
  color
    .map((value) => {
      const v = value / 255;
      return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    })
    .reduce((sum, value, i) => sum + value * [0.2126, 0.7152, 0.0722][i], 0);
const contrast = (a, b) => {
  const values = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (values[0] + 0.05) / (values[1] + 0.05);
};
for (const theme of ['dark', 'light']) {
  test(`${theme}: glass retains AA text over black and white backdrops`, async ({
    page,
  }) => {
    await page.emulateMedia({ colorScheme: theme });
    await page.goto('/auth/sign-in');
    await page.getByRole('button', { name: 'Appearance and settings' }).click();
    const tokens = await page.evaluate(() => {
      const probe = document.createElement('span');
      document.body.append(probe);
      const result = {};
      for (const name of [
        'material-fill',
        'glass-highlight',
        'ink',
        'ink-secondary',
        'lens-fill',
      ]) {
        probe.style.color = `var(--${name})`;
        result[name] = getComputedStyle(probe).color;
      }
      probe.remove();
      return result;
    });
    for (const backdrop of [
      [0, 0, 0],
      [255, 255, 255],
    ]) {
      const fill = composite(channels(tokens['material-fill']), backdrop);
      const highlight = composite(channels(tokens['glass-highlight']), fill);
      for (const background of [fill, highlight, channels(tokens['lens-fill'])])
        for (const ink of ['ink', 'ink-secondary'])
          expect(
            contrast(channels(tokens[ink]), background),
            `${ink} on ${background}`,
          ).toBeGreaterThanOrEqual(4.5);
    }
    // The tablet breakpoint must expose one transport, including at exactly 768px.
    await page.setViewportSize({ width: 768, height: 960 });
    await expect(page.locator('.transport-mobile')).toBeHidden();
    await expect(page.locator('.transport-main')).toBeVisible();
    await expect(
      page
        .locator('.transport-bar')
        .getByRole('button', { name: 'Open queue', exact: true })
        .filter({ visible: true }),
    ).toHaveCount(1);
    // The floating panel, not its inner lens, owns the one filtering plane.
    expect(
      await page
        .locator('.glass-switch-lens')
        .evaluate((node) => getComputedStyle(node).backdropFilter),
    ).toBe('none');
    for (const selector of ['.auth-form', '.field input'])
      for (const node of await page.locator(selector).all())
        expect(
          await node.evaluate((node) => getComputedStyle(node).backdropFilter),
        ).toBe('none');
  });

  test(`${theme}: solid, contrast, motion and unsupported-CSS fallbacks`, async ({
    page,
  }) => {
    await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
    await page.goto('/auth/sign-in');
    await page.getByRole('button', { name: 'Appearance and settings' }).click();
    const assertFlat = async () => {
      for (const selector of [
        '.floating-nav',
        '.appearance-panel',
        '.glass-switch-lens',
      ]) {
        const css = await page.locator(selector).evaluate((node) => {
          const css = getComputedStyle(node);
          return {
            filter: css.backdropFilter,
            image: css.backgroundImage,
            shadow: css.boxShadow,
          };
        });
        expect(css.filter).toBe('none');
        expect(css.shadow).toBe('none');
        expect(
          css.image.split(',').every((layer) => layer.trim() === 'none'),
        ).toBe(true);
      }
    };
    await page.evaluate(
      () => (document.documentElement.dataset.opaque = 'true'),
    );
    await assertFlat();
    await page.evaluate(
      () => (document.documentElement.dataset.opaque = 'false'),
    );
    await page.emulateMedia({ contrast: 'more', reducedMotion: 'reduce' });
    await assertFlat();
    await page.emulateMedia({
      forcedColors: 'active',
      contrast: 'no-preference',
      reducedMotion: 'reduce',
    });
    await assertFlat();
    await page.emulateMedia({ forcedColors: 'none', reducedMotion: 'reduce' });
    expect(
      await page
        .locator('.glass-switch-lens')
        .evaluate((node) => getComputedStyle(node).transitionDuration),
    ).toBe('0s');
    // Controlled CSS feature simulation: select the actual application's solid
    // @supports branch. This is not evidence from an unsupported browser engine.
    await page.evaluate(() => {
      for (const sheet of document.styleSheets) {
        for (let i = sheet.cssRules.length - 1; i >= 0; i--) {
          const rule = sheet.cssRules[i];
          if (
            !(rule instanceof CSSSupportsRule) ||
            !rule.conditionText.includes('backdrop-filter')
          )
            continue;
          const fallback = rule.conditionText.startsWith('not');
          const children = [...rule.cssRules].map((child) => child.cssText);
          sheet.deleteRule(i);
          if (fallback)
            for (const child of children.reverse()) sheet.insertRule(child, i);
        }
      }
    });
    expect(
      await page
        .locator('.floating-nav')
        .evaluate((node) => getComputedStyle(node).backdropFilter),
    ).toBe('none');
    expect(
      await page
        .locator('.floating-nav')
        .evaluate((node) => getComputedStyle(node).backgroundImage),
    ).toBe('none');
    await page.keyboard.press('Escape');
    await page.getByLabel('Username', { exact: true }).focus();
    expect(
      await page
        .getByLabel('Username', { exact: true })
        .evaluate((node) => getComputedStyle(node).outlineStyle),
    ).toBe('solid');
  });
}
