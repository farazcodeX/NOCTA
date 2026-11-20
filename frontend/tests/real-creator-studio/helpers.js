import { expect } from '@playwright/test';
import { execFile as execCallback } from 'node:child_process';
import { promisify } from 'node:util';
export const exec = promisify(execCallback);
export async function api(page, operation, options = {}) {
  return page.evaluate(
    async ({ operation, options }) => {
      const { authClient } = await import('/src/authentication/client.js');
      return authClient().request(operation, options);
    },
    { operation, options },
  );
}
export async function login(page, path = '/studio', username = 'm3_composer') {
  await page.bringToFront();
  await page.goto(`/auth/sign-in?returnTo=${encodeURIComponent(path)}`);
  await page.getByLabel('Username', { exact: true }).fill(username);
  await page
    .getByLabel('Password', { exact: true })
    .fill('Night-music-4829!long');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.locator('main h1')).toBeVisible();
  await expect(page).not.toHaveURL(/auth\/sign-in/);
}
export async function visit(page, path) {
  await page.bringToFront();
  await page.evaluate((path) => {
    history.pushState({}, '', path);
    dispatchEvent(new PopStateEvent('popstate'));
  }, path);
  await page.waitForLoadState('networkidle');
  await expect(page.locator('main .placeholder')).toHaveCount(0);
}
export async function python(code) {
  return (
    await exec(
      'docker',
      [
        'exec',
        '-e',
        `POSTGRES_DB=${process.env.NOCTA_TEST_CREATOR_DATABASE}`,
        '-e',
        `NOCTA_MEDIA_ROOT=${process.env.NOCTA_TEST_CREATOR_MEDIA}`,
        process.env.NOCTA_TEST_CREATOR_WEB,
        'python',
        '-c',
        `import django;django.setup();${code}`,
      ],
      { maxBuffer: 80 * 1024 * 1024 },
    )
  ).stdout.trim();
}
export async function fixture(long = false) {
  if (long) {
    const data = await python(
      "import base64,subprocess;from django.conf import settings;p=settings.MEDIA_ROOT/'studio-long.wav';subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','sine=duration=240','-ac','2','-ar','44100',str(p)],check=True);print(base64.b64encode(p.read_bytes()).decode())",
    );
    return {
      name: 'recording.wav',
      mimeType: 'audio/wav',
      buffer: Buffer.from(data, 'base64'),
    };
  }
  const data = await python(
    "import base64;from django.conf import settings;print(base64.b64encode((settings.MEDIA_ROOT/'synthetic.mp3').read_bytes()).decode())",
  );
  return {
    name: 'recording.mp3',
    mimeType: 'audio/mpeg',
    buffer: Buffer.from(data, 'base64'),
  };
}
export async function worker(action) {
  await exec('docker', [
    'kill',
    '--signal',
    action === 'pause' ? 'STOP' : 'CONT',
    process.env.NOCTA_TEST_CREATOR_WORKER,
  ]);
}
export async function state(page, expected) {
  const names = {
    ready: 'Ready — activated by the server',
    queued: 'Queued for processing',
    processing: 'Processing audio',
    failed: /^Processing failed(?: —.*)?$/,
    rejected: 'Media rejected — choose a new file',
    cancelled: 'Upload cancelled',
  };
  for (let i = 0; i < 40; i++) {
    if (await page.getByText(names[expected], { exact: true }).isVisible())
      return;
    const refresh = page.getByRole('button', {
      name: 'Refresh upload status',
      exact: true,
    });
    if (await refresh.isEnabled()) await refresh.click();
    await page.waitForTimeout(700);
  }
  await expect(page.getByText(names[expected], { exact: true })).toBeVisible();
}
export async function draft(page, title) {
  await visit(page, '/studio/new');
  await page.getByLabel('Track title', { exact: true }).fill(title);
  await page
    .getByLabel('Description', { exact: true })
    .fill('A real private recording.');
  await page
    .getByRole('button', { name: 'Create private draft', exact: true })
    .click();
  await expect(
    page.getByRole('heading', { name: title, level: 1 }),
  ).toBeVisible();
  return new URL(page.url()).pathname.split('/').at(-1);
}
export async function attestUpload(page) {
  await page
    .getByRole('combobox', { name: 'Composition rights basis' })
    .selectOption('original_work');
  await page
    .getByRole('combobox', { name: 'Master recording rights basis' })
    .selectOption('original_recording');
  await page
    .getByRole('combobox', { name: 'Artwork rights basis' })
    .selectOption('original_work');
  const declaration = page.getByRole('group', { name: 'Rights declaration' });
  for (const input of await declaration.getByRole('checkbox').all())
    await input.check();
}
export async function upload(page, file, replacement = false) {
  await page.getByLabel('Audio file', { exact: true }).setInputFiles(file);
  await attestUpload(page);
  await page
    .getByRole('button', {
      name: replacement ? 'Upload replacement' : 'Upload audio',
      exact: true,
    })
    .click();
}
export async function confirm(page, action) {
  await page
    .getByRole('button', { name: `${action} track`, exact: true })
    .click();
  await page
    .getByRole('button', {
      name: `Confirm ${action.toLowerCase()}`,
      exact: true,
    })
    .click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
}
export async function active(id) {
  return python(
    `from apps.audio.models import AudioAsset;print(AudioAsset.objects.get(track_id='${id}').active_version_id)`,
  );
}
export async function shot(page, name, scroll = true) {
  if (scroll) await page.evaluate(() => window.scrollTo(0, 0));
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `docs/screenshots/m9/${name}.png` });
}
