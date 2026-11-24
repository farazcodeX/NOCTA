import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

for (const width of [375, 768, 1440]) {
  test(`related music is reachable with keyboard and queue at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 850 });
    await page.emulateMedia({
      reducedMotion: 'reduce',
      colorScheme: width === 768 ? 'light' : 'dark',
    });
    const media = [];
    page.on('request', (request) => {
      if (/playback-ticket|\/stream\//.test(request.url()))
        media.push(request.url());
    });
    await page.goto('/track/44444444-4444-4444-8444-000000000001');
    const related = page.getByRole('region', { name: 'Related music' });
    const rows = related.getByRole('listitem');
    await expect(rows).toHaveCount(4);
    const first = rows.first();
    const link = first.getByRole('link');
    const title = await link.locator('h3').innerText();
    expect(title).toBe('Broken cover study');
    await expect(related.getByText('Midnight Run')).toHaveCount(0);
    await related
      .getByRole('button', { name: 'Load more related tracks' })
      .click();
    await expect(rows).toHaveCount(8);
    const cover = rows.nth(1).locator('.cover');
    const box = await cover.boundingBox();
    expect(box.width).toBeCloseTo(box.height, 0);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    await link.focus();
    await page.keyboard.press('Tab');
    const play = first.getByRole('button', { name: `Play ${title}` });
    await expect(play).toBeFocused();
    expect(
      await play.evaluate((e) => getComputedStyle(e).outlineStyle),
    ).not.toBe('none');
    for (const control of await first.getByRole('button').all()) {
      const bounds = await control.boundingBox();
      expect(Math.min(bounds.width, bounds.height)).toBeGreaterThanOrEqual(44);
      expect(bounds.x + bounds.width).toBeLessThanOrEqual(width);
    }
    await page.keyboard.press('Tab');
    await expect(
      first.getByRole('button', { name: `Add ${title} to queue` }),
    ).toBeFocused();
    await page.keyboard.press('Enter');
    await page.getByRole('button', { name: 'Open queue' }).first().click();
    await expect(
      page.getByRole('dialog').getByText(title, { exact: true }),
    ).toBeVisible();
    await page.keyboard.press('Escape');
    await related.scrollIntoViewIfNeeded();
    const scan = await new AxeBuilder({ page })
      .include('.track-related')
      .analyze();
    expect(scan.violations).toEqual([]);
    await link.click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(title);
    await expect(
      related.getByRole('link', { name: /Midnight Run/ }),
    ).toBeVisible();
    await page.getByRole('link', { name: 'Back to track' }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(
      'Midnight Run',
    );
    expect(media).toEqual([]);
  });
}
