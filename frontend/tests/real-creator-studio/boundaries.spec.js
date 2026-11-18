import { test, expect } from '@playwright/test';
import {
  api,
  login,
  python,
  visit,
  fixture,
  upload,
  state,
  worker,
} from './helpers';
async function attempt(page, operation, options = {}) {
  return page.evaluate(
    async ({ operation, options }) => {
      const { authClient } = await import('/src/authentication/client.js');
      try {
        return {
          data: await authClient().request(operation, options),
          status: 200,
        };
      } catch (error) {
        return { status: error.status };
      }
    },
    { operation, options },
  );
}
async function content(page, id, bytes) {
  return page.evaluate(
    async ({ id, bytes }) => {
      const { authClient } = await import('/src/authentication/client.js');
      const form = new FormData();
      form.append(
        'file',
        new File([new Uint8Array(bytes)], 'actual.mp3', { type: 'audio/mpeg' }),
      );
      try {
        await authClient().request('uploads_content_update', {
          parameters: { id },
          payload: form,
        });
        return 200;
      } catch (error) {
        return error.status;
      }
    },
    { id, bytes },
  );
}
test('real size, checksum, idempotency, expiry, quota, pending limits and moderation boundaries', async ({
  page,
}) => {
  await login(page);
  const tracks = [];
  const create = async () => {
    const track = await api(page, 'tracks_create', {
      payload: {
        title: 'Boundary recording',
        visibility: 'private',
        status: 'draft',
      },
    });
    tracks.push(track.id);
    return track.id;
  };
  const initiate = (id, payload, key = crypto.randomUUID()) =>
    api(page, 'tracks_uploads_create', {
      parameters: { id },
      payload,
      idempotencyKey: key,
    });
  const cancel = (id) => api(page, 'uploads_destroy', { parameters: { id } });
  const id = await create();
  const key = crypto.randomUUID();
  let session = await initiate(
    id,
    { expected_bytes: 100, replace: false },
    key,
  );
  expect(
    (await initiate(id, { expected_bytes: 100, replace: false }, key)).id,
  ).toBe(session.id);
  expect(
    (
      await attempt(page, 'tracks_uploads_create', {
        parameters: { id },
        payload: { expected_bytes: 101 },
        idempotencyKey: key,
      })
    ).status,
  ).toBe(409);
  const bytes = Array.from(Buffer.from('ID3' + 'a'.repeat(97)));
  expect(await content(page, session.id, [...bytes, 1])).toBe(400);
  expect(
    (await api(page, 'uploads_retrieve', { parameters: { id: session.id } }))
      .state,
  ).toBe('cancelled');
  session = await initiate(id, {
    expected_bytes: bytes.length,
    sha256: '0'.repeat(64),
  });
  expect(await content(page, session.id, bytes)).toBe(400);
  session = await initiate(id, { expected_bytes: bytes.length });
  expect(await content(page, session.id, bytes.slice(0, -1))).toBe(400);
  session = await initiate(id, { expected_bytes: bytes.length });
  await python(
    `from apps.audio.models import UploadSession;from django.utils import timezone;from datetime import timedelta;UploadSession.objects.filter(pk='${session.id}').update(expires_at=timezone.now()-timedelta(seconds=1));from apps.audio.cleanup import cleanup;cleanup()`,
  );
  expect(
    (await api(page, 'uploads_retrieve', { parameters: { id: session.id } }))
      .state,
  ).toBe('expired');
  expect(
    (
      await attempt(page, 'uploads_complete_create', {
        parameters: { id: session.id },
      })
    ).status,
  ).toBe(409);
  const quota = await python(
    "from django.contrib.auth import get_user_model;u=get_user_model().objects.get(username='m3_composer');print(u.quota_bytes);u.quota_bytes=u.used_bytes;u.save(update_fields=['quota_bytes'])",
  );
  try {
    expect(
      (
        await attempt(page, 'tracks_uploads_create', {
          parameters: { id },
          payload: { expected_bytes: 100 },
        })
      ).status,
    ).toBe(400);
  } finally {
    await python(
      `from django.contrib.auth import get_user_model;get_user_model().objects.filter(username='m3_composer').update(quota_bytes=${quota})`,
    );
  }
  const settings = await api(page, 'me_upload_settings_retrieve');
  const pending = [];
  for (let i = 0; i < settings.max_pending_uploads; i++)
    pending.push((await initiate(await create(), { expected_bytes: 100 })).id);
  expect(
    (
      await attempt(page, 'tracks_uploads_create', {
        parameters: { id },
        payload: { expected_bytes: 100 },
      })
    ).status,
  ).toBe(400);
  for (const pendingId of pending) await cancel(pendingId);
  const caseId = await python(
    `from apps.catalog.models import Track;from apps.moderation.models import Case,ContentRestriction;track=Track.objects.get(pk='${id}');c=Case.objects.create(track=track,category='abuse');ContentRestriction.objects.create(case=c,track=track,actor=track.owner,kind='quarantine',reason='internal-only');print(c.pk)`,
  );
  expect(
    (
      await attempt(page, 'tracks_uploads_create', {
        parameters: { id },
        payload: { expected_bytes: 100 },
      })
    ).status,
  ).toBe(404);
  await python(
    `from apps.moderation.models import ContentRestriction,AccountEnforcement;from django.utils import timezone;from apps.catalog.models import Track;ContentRestriction.objects.filter(case_id='${caseId}').update(ended_at=timezone.now());t=Track.objects.get(pk='${id}');AccountEnforcement.objects.create(case_id='${caseId}',actor=t.owner,account=t.owner,kind='publish',reason='internal-only')`,
  );
  try {
    expect(
      (
        await attempt(page, 'tracks_publication_create', {
          parameters: { id },
          payload: { status: 'published' },
        })
      ).status,
    ).toBe(403);
  } finally {
    await python(
      `from apps.moderation.models import AccountEnforcement;from django.utils import timezone;AccountEnforcement.objects.filter(case_id='${caseId}').update(ended_at=timezone.now())`,
    );
  }
  await python(
    `from apps.moderation.models import Evidence;Evidence.objects.create(case_id='${caseId}',metadata={'test':'retention'})`,
  );
  expect(
    (await attempt(page, 'tracks_destroy', { parameters: { id } })).status,
  ).toBe(403);
  expect(
    (await api(page, 'tracks_retrieve', { parameters: { id } })).status,
  ).toBe('draft');
  // Discard the isolated database after testing; do not mutate retained evidence.
  for (const track of tracks.filter((track) => track !== id))
    await api(page, 'tracks_destroy', { parameters: { id: track } });
});

test('real maximum explicit processing retries preserve the active audio', async ({
  page,
}) => {
  await login(page);
  const track = await api(page, 'tracks_create', {
    payload: { title: 'Retry bounds', visibility: 'private', status: 'draft' },
  });
  await visit(page, `/studio/tracks/${track.id}`);
  const file = await fixture();
  // First-upload failure must not claim there was a previous ready version.
  await worker('pause');
  try {
    await upload(page, file);
    await state(page, 'queued');
    const first = (
      await api(page, 'me_uploads_list', { query: { track: track.id } })
    ).results[0];
    await python(
      `from apps.audio.models import UploadSession;from django.conf import settings;p=settings.MEDIA_ROOT/UploadSession.objects.get(pk='${first.id}').version.original_key;p.rename(str(p)+'.held')`,
    );
    await worker('unpause');
    await state(page, 'failed');
    await expect(
      page.getByText('Processing failed — retry when available', {
        exact: true,
      }),
    ).toBeVisible();
    await python(
      `from apps.audio.models import UploadSession;from django.conf import settings;from pathlib import Path;p=settings.MEDIA_ROOT/UploadSession.objects.get(pk='${first.id}').version.original_key;Path(str(p)+'.held').rename(p)`,
    );
    await page
      .getByRole('button', { name: 'Retry processing', exact: true })
      .click();
    await state(page, 'ready');
  } finally {
    await worker('unpause').catch(() => {});
  }

  await worker('pause');
  try {
    await upload(page, file, true);
    await state(page, 'queued');
    const session = (
      await api(page, 'me_uploads_list', { query: { track: track.id } })
    ).results[0];
    await python(
      `from apps.audio.models import UploadSession;from django.conf import settings;p=settings.MEDIA_ROOT/UploadSession.objects.get(pk='${session.id}').version.original_key;p.rename(str(p)+'.held')`,
    );
    await worker('unpause');
    await state(page, 'failed');
    for (let i = 0; i < 3; i++) {
      await page
        .getByRole('button', { name: 'Retry processing', exact: true })
        .click();
      await expect
        .poll(
          async () =>
            (
              await api(page, 'uploads_retrieve', {
                parameters: { id: session.id },
              })
            ).retries,
        )
        .toBe(i + 1);
      // Wait for a new actual failure, rather than the previous failed render.
      await expect
        .poll(
          async () =>
            (
              await api(page, 'uploads_retrieve', {
                parameters: { id: session.id },
              })
            ).state,
        )
        .toBe('failed');
      await state(page, 'failed');
    }
    await page
      .getByRole('button', { name: 'Refresh upload status', exact: true })
      .click();
    await expect(
      page.getByRole('button', { name: 'Retry processing', exact: true }),
    ).toHaveCount(0);
    expect(
      (
        await attempt(page, 'uploads_retry_create', {
          parameters: { id: session.id },
        })
      ).status,
    ).toBe(409);
    expect(
      (await api(page, 'tracks_retrieve', { parameters: { id: track.id } }))
        .audio_state,
    ).toBe('ready');
    await page
      .getByRole('button', { name: 'Cancel upload', exact: true })
      .click();
    await state(page, 'cancelled');
    await api(page, 'tracks_destroy', { parameters: { id: track.id } });
  } finally {
    await worker('unpause').catch(() => {});
  }
});
