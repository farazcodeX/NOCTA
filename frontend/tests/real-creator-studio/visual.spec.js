import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import {
  attestUpload,
  api,
  login,
  visit,
  fixture,
  draft,
  state,
  confirm,
  worker,
  python,
  shot,
} from './helpers';
for (const width of [375, 768, 1440])
  for (const theme of ['dark', 'light']) {
    test(`creator states ${width}px ${theme}`, async ({ page, browser }) => {
      await page.setViewportSize({ width, height: 960 });
      await page.addInitScript((theme) => {
        localStorage.setItem('nocta-appearance', theme);
      }, theme);
      await login(page, '/studio', 'm9_empty');
      const existing = await api(page, 'me_tracks_list', {
        query: { page_size: 100 },
      });
      for (const track of existing.results)
        await api(page, 'tracks_destroy', { parameters: { id: track.id } });
      if (existing.results.length) {
        await page.reload();
        await login(page, '/studio', 'm9_empty');
      }
      await visit(page, '/studio/tracks');
      await visit(page, '/studio');
      // Only appearance preferences are persisted; authenticated data stays in memory.
      await page.evaluate((theme) => {
        document.documentElement.dataset.theme = theme;
      }, theme);
      const snap = (name, scroll = true) =>
        shot(page, `${width}-${theme}-${name}`, scroll);
      await expect(
        page.getByText(
          'Your private drafts and releases will appear here. Start by creating a track.',
          { exact: true },
        ),
      ).toBeVisible();
      await snap('empty');
      const id = await draft(page, `Quiet currents ${width} ${theme}`);
      await page.getByLabel('Genre', { exact: true }).fill('ambient');
      await page
        .getByRole('button', { name: 'Save metadata', exact: true })
        .click();
      await expect(
        page.getByText('Metadata saved.', { exact: true }),
      ).toBeVisible();
      await snap('metadata');
      const artwork = await python(
        "import base64;from pathlib import Path;print(base64.b64encode(Path('/fixtures/art/blue-blocks.png').read_bytes()).decode())",
      );
      await page.getByLabel('Track artwork', { exact: true }).setInputFiles({
        name: 'art.png',
        mimeType: 'image/png',
        buffer: Buffer.from(artwork, 'base64'),
      });
      await page
        .getByRole('img', { name: 'Selected artwork preview' })
        .scrollIntoViewIfNeeded();
      await snap('artwork-preview', false);
      await page
        .getByRole('button', { name: 'Clear selection', exact: true })
        .click();
      await visit(page, '/studio/new');
      await snap('upload-form');
      await visit(page, `/studio/tracks/${id}`);
      await worker('pause');
      try {
        const file = await fixture(true);
        await page
          .getByLabel('Audio file', { exact: true })
          .setInputFiles(file);
        await attestUpload(page);
        await snap('file-selected');
        let release;
        const barrier = new Promise((resolve) => {
          release = resolve;
        });
        await page.route('**/api/v1/uploads/*/content/', async (route) => {
          await barrier;
          await route.continue();
        });
        await page
          .getByRole('button', { name: 'Upload audio', exact: true })
          .click();
        try {
          await expect(
            page.getByRole('progressbar', { name: 'File transfer' }),
          ).toBeVisible();
          await snap('upload-progress');
        } finally {
          release();
        }
        await state(page, 'queued');
        await page.unroute('**/api/v1/uploads/*/content/');
        // Capture actual worker processing, pausing only this test's worker once it claims the job.
        await worker('unpause');
        let processing = false;
        for (let i = 0; i < 40; i++) {
          const value = await python(
            `from apps.audio.models import UploadSession;print(UploadSession.objects.filter(track_id='${id}').latest('created_at').state)`,
          );
          if (value === 'processing') {
            await worker('pause');
            processing = true;
            break;
          }
          if (value === 'ready') break;
        }
        if (processing) {
          await state(page, 'processing');
          await snap('processing');
          await worker('unpause');
        } else
          throw new Error(
            'Real processing state was too brief to capture; use a longer valid fixture.',
          );
        await state(page, 'ready');
        await snap('ready');
        await page
          .getByRole('combobox', { name: 'Visibility', exact: true })
          .selectOption('public');
        await page
          .getByRole('button', { name: 'Save metadata', exact: true })
          .click();
        await expect(
          page.getByText('Metadata saved.', { exact: true }),
        ).toBeVisible();
        await page
          .getByRole('button', { name: 'Publish track', exact: true })
          .click();
        await snap('publish-confirmation');
        await page
          .getByRole('button', { name: 'Confirm publish', exact: true })
          .click();
        await expect(page.getByRole('dialog')).toHaveCount(0);
        await snap('published');
        await page
          .getByLabel('Audio file', { exact: true })
          .setInputFiles(file);
        await attestUpload(page);
        await page
          .getByRole('heading', { name: 'Replace audio', exact: true })
          .scrollIntoViewIfNeeded();
        await snap('replacement', false);
        // Genuine transient failure, retained original, and a server-authorized retry.
        await worker('pause');
        await page
          .getByRole('button', { name: 'Upload replacement', exact: true })
          .click();
        await state(page, 'queued');
        const uploads = await api(page, 'me_uploads_list', {
          query: { track: id },
        });
        const session = uploads.results[0];
        await python(
          `from apps.audio.models import UploadSession;from django.conf import settings;p=settings.MEDIA_ROOT/UploadSession.objects.get(pk='${session.id}').version.original_key;p.rename(str(p)+'.held')`,
        );
        await worker('unpause');
        await state(page, 'failed');
        await snap('failed');
        await page
          .getByRole('button', { name: 'Cancel upload', exact: true })
          .click();
        await state(page, 'cancelled');
        await confirm(page, 'Unpublish');
        await snap('unpublished');
        await visit(page, '/studio/tracks');
        await snap('my-tracks');
        await visit(page, '/studio');
        await expect(page.getByText('1 drafts', { exact: true })).toBeVisible();
        await snap('overview');
        const violations = (
          await new AxeBuilder({ page }).analyze()
        ).violations.filter((v) => ['critical', 'serious'].includes(v.impact));
        expect(violations).toEqual([]);
        await page.evaluate(() => {
          document.documentElement.style.fontSize = '200%';
        });
        await snap('overview-200pct');
        expect(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        ).toBe(true);
        await page.evaluate(() => {
          document.documentElement.style.fontSize = '';
        });
        await visit(page, `/studio/tracks/${id}`);
        await page.evaluate(() => {
          document.documentElement.style.fontSize = '200%';
        });
        await snap('editor-200pct');
        expect(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        ).toBe(true);
        await page.evaluate(() => {
          document.documentElement.style.fontSize = '';
        });
        await confirm(page, 'Delete');
      } finally {
        await worker('unpause').catch(() => {});
      }
      const restrictedContext = await browser.newContext({
        viewport: { width, height: 960 },
      });
      const restricted = await restrictedContext.newPage();
      await login(restricted, '/studio/new', 'm3_listener');
      await restricted.evaluate((theme) => {
        document.documentElement.dataset.theme = theme;
      }, theme);
      await expect(
        restricted.getByText('Creator access required', { exact: true }),
      ).toBeVisible();
      await shot(restricted, `${width}-${theme}-restriction`);
      await restrictedContext.close();
    });
  }
