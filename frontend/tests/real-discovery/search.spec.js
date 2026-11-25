import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

for (const [width, height] of [
  [1440, 900],
  [1920, 1080],
  [1280, 800],
  [1024, 768],
  [768, 1024],
  [390, 844],
  [375, 812],
]) {
  test(`M23 search at ${width} × ${height}`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height });
    await page.emulateMedia({
      reducedMotion: 'reduce',
      colorScheme: width === 768 ? 'light' : 'dark',
    });
    const capture = async (name) => {
      await expect
        .poll(() =>
          page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        )
        .toBe(true);
      // Lazy media outside the shelf viewport may legitimately stay unloaded.
      await page.evaluate(() =>
        Promise.all(
          [...document.images]
            .filter((image) => {
              const bounds = image.getBoundingClientRect();
              return (
                bounds.top < innerHeight &&
                bounds.left < innerWidth &&
                bounds.right > 0
              );
            })
            .map((image) => image.decode().catch(() => {})),
        ),
      );
      const directory = process.env.NOCTA_SEARCH_CAPTURES;
      await page.screenshot({
        path: directory
          ? `${directory}/${width}-${name}.png`
          : testInfo.outputPath(name + '.png'),
      });
    };
    await page.goto('/search');
    const shelf = page.getByRole('region', { name: 'Recently released' });
    await expect(shelf.locator('img').first()).toBeVisible();
    await expect(page.getByRole('link', { name: /^ambient/ })).toBeVisible();
    await capture('explore');
    const input = page.getByRole('searchbox', { name: 'Search catalog' });
    await input.fill('aurora');
    const results = page.getByRole('region', { name: 'Search results' });
    const first = results.locator('a.search-result').first();
    await expect(first).toBeVisible();
    await input.press('ArrowDown');
    await expect(first).toBeFocused();
    expect(
      await first.evaluate((el) => getComputedStyle(el).outlineStyle),
    ).not.toBe('none');
    await capture('matches');
    await page.keyboard.press('Escape');
    await expect(input).toBeFocused();
    expect(
      (
        await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
          .analyze()
      ).violations,
    ).toEqual([]);
    await page
      .getByRole('button', { name: 'Add M3 Aurora 14 to queue' })
      .click();
    await page.getByRole('button', { name: 'Artists', exact: true }).click();
    await input.fill('m3_composer');
    await expect(first).toContainText('m3_composer');
    await input.press('ArrowDown');
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/profiles\/m3_composer/);
    await page.getByRole('link', { name: 'Back to Search' }).click();
    await expect(input).toHaveValue('m3_composer');
    await page.getByRole('button', { name: 'Open queue' }).click();
    await expect(
      page.getByRole('dialog').getByText('M3 Aurora 14', { exact: true }),
    ).toBeVisible();
  });
}
