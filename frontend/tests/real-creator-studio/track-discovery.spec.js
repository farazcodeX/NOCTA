import { expect, test } from '@playwright/test';
import { join } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import { confirm, draft, login, python, visit } from './helpers';

test('creator track search, sort, pagination and editor return', async ({
  page,
}, testInfo) => {
  const fixtures = JSON.parse(
    await python(
      "import json;from django.contrib.auth import get_user_model;from apps.catalog.models import Track;from apps.audio.models import AudioAsset;from django.utils import timezone;from datetime import timedelta;owner=get_user_model().objects.get(username='m3_composer');rows=[Track.objects.create(owner=owner,title=f'M42 Night {n:02d}') for n in range(1,15)];now=timezone.now()+timedelta(days=1);[Track.objects.filter(pk=row.pk).update(created_at=now-timedelta(minutes=15-n)) for n,row in enumerate(rows,1)];[AudioAsset.objects.create(track=row,original_bytes=0,reserved_bytes=0,state='ready' if n<14 else 'failed') for n,row in enumerate(rows,1)];print(json.dumps([str(row.pk) for row in rows]))",
    ),
  );
  const search = page.getByRole('searchbox', { name: 'Search your tracks' });
  const sort = page.getByLabel('Sort by');
  const publication = page.getByLabel('Publication');
  const audio = page.getByLabel('Active audio');
  const tracks = page.locator('.studio-track-title');
  const heading = page.getByRole('heading', { name: 'My tracks' });
  const form = page.getByRole('search', { name: 'My tracks' });
  const screenPath = (name) =>
    process.env.NOCTA_M42_SCREENSHOTS
      ? join(process.env.NOCTA_M42_SCREENSHOTS, `${name}.png`)
      : testInfo.outputPath(`${name}.png`);
  async function capture(name) {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({
      path: screenPath(name),
      fullPage: false,
      animations: 'disabled',
    });
  }

  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page, '/studio/tracks');
  await expect(heading).toBeVisible();
  await expect(sort).toHaveValue('');
  await expect(tracks.first()).toHaveText('M42 Night 14');
  await expect(form).toBeVisible();
  await capture('my-tracks-desktop-1440');

  await search.focus();
  await expect(search).toBeFocused();
  expect(
    await search.evaluate(
      (input) => getComputedStyle(input.parentElement).outlineStyle,
    ),
  ).toBe('solid');
  await page.keyboard.press('Tab');
  await expect(publication).toBeFocused();
  await search.fill('M42 Night');
  await search.press('Enter');
  await expect(page).toHaveURL(/q=M42\+Night/);
  const recent = page.url();
  await expect(tracks.first()).toHaveText('M42 Night 14');
  await expect(tracks).toHaveCount(12);
  await page.getByRole('button', { name: 'Load more studio tracks' }).click();
  await expect(tracks).toHaveCount(14);
  expect(new Set(await tracks.allTextContents()).size).toBe(14);

  await sort.selectOption('oldest');
  await expect(tracks.first()).toHaveText('M42 Night 01');
  await expect(tracks).toHaveCount(12);
  const oldest = page.url();
  await page.goBack();
  await expect(page).toHaveURL(recent);
  await expect(sort).toHaveValue('');
  await expect(tracks).toHaveCount(14);
  await page.goForward();
  await expect(page).toHaveURL(oldest);
  await expect(sort).toHaveValue('oldest');
  await publication.selectOption('draft');
  await audio.selectOption('ready');
  await expect(tracks.first()).toHaveText('M42 Night 01');
  await expect(tracks).toHaveCount(12);
  const filtered = page.url();
  await capture('search-results-desktop-1440');

  await page.getByRole('link', { name: /^Manage\s*M42 Night 01$/ }).click();
  await expect(
    page.getByRole('heading', { name: 'M42 Night 01', exact: true }),
  ).toBeVisible();
  const back = page.getByRole('link', { name: 'Back to My tracks' });
  await expect(back).toHaveAttribute(
    'href',
    new URL(filtered).pathname + new URL(filtered).search,
  );
  await capture('editor-return-desktop-1440');
  await back.click();
  await expect(page).toHaveURL(filtered);

  const firstTrack = page.getByRole('link', {
    name: 'M42 Night 01',
    exact: true,
  });
  await firstTrack.click();
  await page.getByRole('link', { name: 'Return to My Tracks' }).click();
  await expect(page).toHaveURL(filtered);

  await firstTrack.click();
  await confirm(page, 'Delete');
  await expect(page).toHaveURL(filtered);
  await expect(tracks.first()).toHaveText('M42 Night 02');
  await expect(
    page.getByRole('link', { name: 'M42 Night 01', exact: true }),
  ).toHaveCount(0);

  await visit(page, `/studio/tracks/${fixtures[1]}`);
  await expect(back).toHaveAttribute('href', '/studio/tracks');
  await back.click();
  await expect(page).toHaveURL(/\/studio\/tracks$/);
  for (const width of [768, 375]) {
    await page.setViewportSize({ width, height: 900 });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
    for (const control of [search, publication, audio, sort]) {
      const box = await control.boundingBox();
      expect(box.x).toBeGreaterThanOrEqual(0);
      expect(box.x + box.width).toBeLessThanOrEqual(width);
      expect(box.height).toBeGreaterThanOrEqual(44);
    }
    await capture(`my-tracks-${width}`);
  }
  expect(
    await page.evaluate(
      () => matchMedia('(prefers-reduced-motion: reduce)').matches,
    ),
  ).toBe(true);
  const audit = await new AxeBuilder({ page })
    .include('main')
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
    .analyze();
  expect(audit.violations).toEqual([]);

  await search.fill('No recording matches this');
  await audio.selectOption('failed');
  await expect(
    page.getByRole('heading', { name: 'No matching tracks' }),
  ).toBeVisible();
  await capture('empty-search-mobile-375');
  await page.getByRole('button', { name: 'Clear filters' }).click();
  await expect(page).toHaveURL(/\/studio\/tracks$/);
  await expect(search).toHaveValue('');
  await expect(audio).toHaveValue('');
  await expect(tracks.first()).toHaveText('M42 Night 14');
  await page.getByRole('link', { name: 'Overview', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Creator Studio', exact: true }),
  ).toBeVisible();
  await expect(search).toHaveCount(0);
  await page
    .getByRole('navigation', { name: 'Creator Studio' })
    .getByRole('link', { name: 'Upload a track' })
    .click();
  await expect(page.getByLabel('Track title', { exact: true })).toBeVisible();
});

for (const appearance of ['light', 'dark']) {
  for (const width of [1440, 375]) {
    test(`Studio track discovery in ${appearance} appearance at ${width}px`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.emulateMedia({
        colorScheme: appearance,
        reducedMotion: 'reduce',
      });
      await login(page, '/studio', 'm9_empty');

      const root = page.locator('html');
      const checkLayout = async (target = 'main') => {
        await expect(root).toHaveAttribute('data-theme', appearance);
        await expect(root).toHaveCSS('color-scheme', appearance);
        expect(await root.evaluate((el) => el.scrollWidth)).toBeLessThanOrEqual(
          width,
        );
        const audit = await new AxeBuilder({ page })
          .include(target)
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
          .analyze();
        expect(audit.violations).toEqual([]);
      };

      const title = `Artwork session ${appearance} ${width}`;
      await draft(page, title);
      const artworkBytes = await python(
        "import base64;from pathlib import Path;print(base64.b64encode(Path('/fixtures/art/rose-orbit.png').read_bytes()).decode())",
      );
      await page.getByLabel('Track artwork', { exact: true }).setInputFiles({
        name: 'rose-orbit.png',
        mimeType: 'image/png',
        buffer: Buffer.from(artworkBytes, 'base64'),
      });
      await expect(
        page.getByRole('img', { name: 'Selected artwork preview' }),
      ).toBeVisible();
      await page
        .getByRole('button', { name: 'Save metadata', exact: true })
        .click();
      await expect(
        page.getByText('Metadata saved.', { exact: true }),
      ).toBeVisible();
      await page
        .getByRole('link', { name: 'Back to My tracks', exact: true })
        .click();

      const artwork = page.getByRole('img', { name: `Artwork for ${title}` });
      await expect(artwork).toBeVisible();
      await expect
        .poll(() => artwork.evaluate((img) => img.naturalWidth))
        .toBeGreaterThan(0);
      const search = page.getByRole('searchbox', {
        name: 'Search your tracks',
      });
      const publication = page.getByLabel('Publication');
      const audio = page.getByLabel('Active audio');
      const sort = page.getByLabel('Sort by');
      await search.focus();
      await expect(search).toBeFocused();
      await expect(
        page.locator('.studio-track-search .search-field'),
      ).toHaveCSS('outline-style', 'solid');
      await page.keyboard.press('Tab');
      await expect(publication).toBeFocused();
      await checkLayout();
      if (process.env.NOCTA_M42_SCREENSHOTS) {
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.screenshot({
          path: join(
            process.env.NOCTA_M42_SCREENSHOTS,
            `my-tracks-${appearance}-${width}.png`,
          ),
          animations: 'disabled',
        });
      }

      await publication.selectOption('draft');
      await audio.selectOption('failed');
      await sort.selectOption('oldest');
      await search.fill(`No track matches ${title}`);
      await search.press('Enter');
      await expect(
        page.getByRole('heading', { name: 'No matching tracks' }),
      ).toBeVisible();
      await checkLayout();
      await page.getByRole('button', { name: 'Clear filters' }).click();
      await search.fill(title);
      await search.press('Enter');
      const track = page.getByRole('link', { name: title, exact: true });
      await track.click();

      const inlineReturn = page.getByRole('link', {
        name: 'Return to My Tracks',
      });
      await page.getByLabel('Audio file', { exact: true }).press('Tab');
      await expect(inlineReturn).toBeFocused();
      await expect(inlineReturn).toHaveCSS('text-decoration-line', 'underline');
      await expect(inlineReturn).toHaveCSS('outline-style', 'solid');
      await checkLayout();

      const remove = page.getByRole('button', {
        name: 'Delete track',
        exact: true,
      });
      await remove.click();
      const dialog = page.getByRole('dialog', { name: 'Delete track' });
      await expect(dialog).toBeVisible();
      await checkLayout('dialog[open]');
      await page.keyboard.press('Escape');
      await expect(dialog).toBeHidden();
      await expect(remove).toBeFocused();

      if (appearance === 'dark') {
        await page
          .getByRole('button', { name: 'Appearance and settings' })
          .click();
        await page
          .getByLabel('Appearance', { exact: true })
          .selectOption('dark');
        await page.keyboard.press('Escape');
        await page.emulateMedia({ colorScheme: 'light' });
      }
      await inlineReturn.click();
      await expect(search).toHaveValue(title);
      await expect(root).toHaveAttribute('data-theme', appearance);
      if (appearance === 'dark') {
        const destination = new URL(page.url());
        await page.reload();
        await expect(root).toHaveAttribute('data-theme', 'dark');
        await login(
          page,
          destination.pathname + destination.search,
          'm9_empty',
        );
        await expect(search).toHaveValue(title);
        await expect(root).toHaveAttribute('data-theme', 'dark');
      }
    });
  }
}
