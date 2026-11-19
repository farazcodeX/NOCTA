import { test, expect } from '@playwright/test';
import {
  api,
  login,
  visit,
  fixture,
  draft,
  upload,
  state,
  confirm,
  active,
  worker,
  python,
} from './helpers';

test('real create, preview, artwork, credits, publication, replacements, failure recovery, unpublish and delete', async ({
  page,
  browser,
}) => {
  await login(page);
  const id = await draft(page, 'Studio actual upload');
  const file = await fixture();
  await upload(page, file);
  await state(page, 'ready');
  await page
    .getByRole('button', { name: 'Play Studio actual upload', exact: true })
    .click();
  await expect
    .poll(() =>
      page.locator('audio').evaluate((a) => !a.paused && a.currentTime > 0),
    )
    .toBe(true);
  expect(await page.locator('audio').count()).toBe(1);
  const source = await page.locator('audio').evaluate((a) => a.currentSrc);
  let track = await api(page, 'tracks_retrieve', { parameters: { id } });
  expect([track.visibility, track.status, track.audio_state]).toEqual([
    'private',
    'draft',
    'ready',
  ]);
  await page.getByLabel('Genre', { exact: true }).fill('Ambient');
  await page.getByLabel('Tags', { exact: true }).fill('night, studio');
  await page
    .getByRole('button', { name: 'Credit yourself', exact: true })
    .click();
  const artwork = await python(
    "import base64;from pathlib import Path;print(base64.b64encode(Path('/fixtures/art/rose-orbit.png').read_bytes()).decode())",
  );
  await page.getByLabel('Track artwork', { exact: true }).setInputFiles({
    name: 'rose.png',
    mimeType: 'image/png',
    buffer: Buffer.from(artwork, 'base64'),
  });
  await expect(
    page.getByRole('img', { name: 'Selected artwork preview' }),
  ).toBeVisible();
  await page
    .getByRole('combobox', { name: 'Visibility', exact: true })
    .selectOption('public');
  await page
    .getByRole('button', { name: 'Save metadata', exact: true })
    .click();
  await expect(
    page.getByText('Metadata saved.', { exact: true }),
  ).toBeVisible();
  await expect
    .poll(() =>
      page
        .getByRole('img', { name: 'Artwork for Studio actual upload' })
        .evaluate((img) => img.naturalWidth),
    )
    .toBeGreaterThan(0);
  track = await api(page, 'tracks_retrieve', { parameters: { id } });
  expect(track.genre).toBe('ambient');
  expect(track.tags).toEqual(['night', 'studio']);
  expect(track.artists).toContain(track.owner);
  expect(track.status).toBe('draft');
  const followerContext = await browser.newContext();
  const follower = await followerContext.newPage();
  await login(follower, '/profiles/m3_composer', 'm3_listener');
  const follow = follower.getByRole('button', {
    name: 'Follow @m3_composer',
    exact: true,
  });
  await follow.click();
  await expect(
    follower.getByRole('button', {
      name: 'Following @m3_composer',
      exact: true,
    }),
  ).toBeEnabled();
  await page.bringToFront();
  await confirm(page, 'Publish');
  expect(
    (await api(page, 'tracks_retrieve', { parameters: { id } })).status,
  ).toBe('published');
  const notifications = await api(follower, 'notifications_list', {
    query: { page_size: 100 },
  });
  expect(
    notifications.results.some((n) => JSON.stringify(n).includes(id)),
  ).toBe(true);
  const initial = await active(id);
  await upload(page, file, true);
  await state(page, 'ready');
  await expect.poll(() => active(id)).not.toBe(initial);
  const replacement = await active(id);
  expect(
    await page.locator('audio').evaluate((a) => !a.paused && a.currentSrc),
  ).toBe(source);
  await upload(
    page,
    {
      name: 'invalid.mp3',
      mimeType: 'audio/mpeg',
      buffer: Buffer.from('ID3' + 'invalid-audio'.repeat(100)),
    },
    true,
  );
  await state(page, 'rejected');
  expect(await active(id)).toBe(replacement);
  // Rename only this disposable upload's original, provoking a genuine transient fault.
  await worker('pause');
  try {
    await upload(page, file, true);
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
    expect(await active(id)).toBe(replacement);
    await python(
      `from apps.audio.models import UploadSession;from django.conf import settings;from pathlib import Path;p=settings.MEDIA_ROOT/UploadSession.objects.get(pk='${session.id}').version.original_key;Path(str(p)+'.held').rename(p)`,
    );
    await page
      .getByRole('button', { name: 'Retry processing', exact: true })
      .click();
    await state(page, 'ready');
    expect(await active(id)).not.toBe(replacement);
  } finally {
    await worker('unpause').catch(() => {});
  }
  await confirm(page, 'Unpublish');
  expect(
    (await api(page, 'tracks_retrieve', { parameters: { id } })).status,
  ).toBe('draft');
  expect(
    (
      await follower.request.get(
        `${process.env.NOCTA_TEST_API_ORIGIN}/api/v1/tracks/${id}/`,
      )
    ).status(),
  ).toBe(404);
  await confirm(page, 'Delete');
  await expect(
    page.getByRole('heading', { name: 'My tracks', level: 1 }),
  ).toBeVisible();
  await expect
    .poll(() => page.locator('audio').evaluate((a) => a.paused))
    .toBe(true);
  await followerContext.close();
});

test('real recovery, owner isolation, unverified permissions, validation and cancellation', async ({
  page,
  browser,
}) => {
  await login(page);
  const id = await draft(page, 'Recovery recording');
  expect(
    (await api(page, 'me_upload_settings_retrieve')).max_audio_bytes,
  ).toBeGreaterThan(0);
  const session = await api(page, 'tracks_uploads_create', {
    parameters: { id },
    payload: { expected_bytes: 2048, replace: false },
    idempotencyKey: crypto.randomUUID(),
  });
  await page.reload();
  await expect(page).toHaveURL(/auth\/sign-in/);
  await login(page, `/studio/tracks/${id}`);
  await expect(
    page.getByText('Ready for file transfer', { exact: true }),
  ).toBeVisible();
  await expect(page.getByText(/Recovered incomplete transfer/)).toBeVisible();
  await page
    .getByRole('button', { name: 'Cancel upload', exact: true })
    .click();
  await state(page, 'cancelled');
  await upload(page, {
    name: 'notes.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('notes'),
  });
  await expect(
    page.getByText('Choose MP3, WAV, FLAC, AAC, M4A, Ogg Vorbis or Opus.', {
      exact: true,
    }),
  ).toBeVisible();
  const otherContext = await browser.newContext();
  const other = await otherContext.newPage();
  await login(other, '/studio/new', 'm3_listener');
  await expect(
    other.getByText('Creator access required', { exact: true }),
  ).toBeVisible();
  await expect(
    other.getByRole('button', { name: 'Create private draft', exact: true }),
  ).toHaveCount(0);
  expect(
    (await api(other, 'me_uploads_list')).results.some(
      (u) => u.id === session.id,
    ),
  ).toBe(false);
  await visit(other, `/studio/tracks/${id}`);
  await expect(
    other.getByText('Track unavailable', { exact: true }),
  ).toBeVisible();
  await expect(
    other.getByRole('button', { name: 'Delete track', exact: true }),
  ).toHaveCount(0);
  await otherContext.close();
  await confirm(page, 'Delete');
});

test('real credited artist boundaries, enforcement races and transport failure recovery', async ({
  page,
}) => {
  await login(page);
  const guest = await python(
    "from apps.catalog.models import Track;print(Track.objects.get(title='Guest session').pk)",
  );
  await visit(page, `/studio/tracks/${guest}`);
  await expect(
    page.getByText('Owner access required', { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole('button', { name: 'Save metadata', exact: true }),
  ).toHaveCount(0);
  const retained = await api(page, 'tracks_create', {
    payload: {
      title: 'Restricted metadata draft',
      visibility: 'private',
      status: 'draft',
    },
  });
  const caseId = await python(
    "from django.contrib.auth import get_user_model;from apps.moderation.models import Case,AccountEnforcement;u=get_user_model().objects.get(username='m3_composer');c=Case.objects.create(account=u,category='abuse');AccountEnforcement.objects.create(case=c,actor=u,account=u,kind='interaction',reason='internal-test-reason');print(c.pk)",
  );
  try {
    // Metadata creation follows interaction policy, while audio upload has its own capability.
    await page.reload();
    await login(page, '/studio/new');
    await expect(
      page.getByText('Creator access required', { exact: true }),
    ).toBeVisible();
    await visit(page, `/studio/tracks/${retained.id}`);
    await expect(page.getByLabel('Audio file', { exact: true })).toBeEnabled();
    await expect(
      page.getByRole('button', { name: 'Save metadata', exact: true }),
    ).toHaveCount(0);
    await python(
      `from apps.moderation.models import AccountEnforcement;from django.utils import timezone;AccountEnforcement.objects.filter(case_id='${caseId}').update(ended_at=timezone.now())`,
    );
    await page.reload();
    await login(page, '/studio/new');
    // A restriction arriving after the UI check is still enforced by Django.
    await python(
      `from apps.moderation.models import AccountEnforcement;AccountEnforcement.objects.filter(case_id='${caseId}').update(kind='upload',ended_at=None)`,
    );
    await page
      .getByLabel('Track title', { exact: true })
      .fill('Enforcement race');
    await page
      .getByRole('button', { name: 'Create private draft', exact: true })
      .click();
    await expect(
      page.getByText(/This operation is not permitted/),
    ).toBeVisible();
    expect(await page.locator('body').innerText()).not.toContain(
      'internal-test-reason',
    );
    await page.reload();
    await login(page, '/studio/new');
    await expect(
      page.getByText('Creator access required', { exact: true }),
    ).toBeVisible();
  } finally {
    await python(
      `from apps.moderation.models import AccountEnforcement;from django.utils import timezone;AccountEnforcement.objects.filter(case_id='${caseId}').update(ended_at=timezone.now())`,
    );
  }
  await api(page, 'tracks_destroy', { parameters: { id: retained.id } });
  await page.reload();
  await login(page);
  const id = await draft(page, 'Network recovery');
  await page.route('**/api/v1/tracks/*/uploads/', (route) =>
    route.abort('connectionfailed'),
  );
  await upload(page, await fixture());
  await expect(page.getByText(/The operation was not confirmed/)).toBeVisible();
  await page.unroute('**/api/v1/tracks/*/uploads/');
  await page.getByRole('button', { name: 'Upload audio', exact: true }).click();
  await state(page, 'ready');
  const history = await api(page, 'me_uploads_list', { query: { track: id } });
  expect(history.count).toBe(1);
  await confirm(page, 'Delete');
});
