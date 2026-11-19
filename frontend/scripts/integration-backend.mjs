// Shared lifecycle extracted from the existing M2/M3 runners. Never uses the development DB.
import { spawn, execFile as execFileCallback } from 'node:child_process';
import { promisify } from 'node:util';
import { mkdtemp, mkdir, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { resolve, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createServer } from 'node:net';
import { chromium } from '@playwright/test';
const frontend = resolve(fileURLToPath(new URL('..', import.meta.url)));
const root = resolve(frontend, '..');
async function requireFreePort(port) {
  const probe = createServer();
  await new Promise((resolve, reject) => {
    probe.once('error', reject);
    probe.listen(port, '127.0.0.1', resolve);
  });
  await new Promise((resolve) => probe.close(resolve));
}
async function rasterizeFixtures(directory) {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_EXECUTABLE_PATH,
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 400, height: 400 },
    });
    for (const name of ['violet-disc', 'rose-orbit', 'blue-blocks']) {
      const svg = await readFile(
        join(frontend, 'src/assets', `${name}.svg`),
        'utf8',
      );
      await page.setContent(
        `<style>body{margin:0}svg{width:400px;height:400px;display:block}</style>${svg}`,
      );
      await page
        .locator('svg')
        .screenshot({ path: join(directory, `${name}.png`) });
    }
  } finally {
    await browser.close();
  }
}
export async function runIntegration({ kind, port, config }) {
  if (kind === 'creator-studio') return runCreatorIntegration({ port, config });
  await requireFreePort(port);
  const temporary = await mkdtemp(join(tmpdir(), 'nocta-integration-'));
  const mail = join(temporary, 'mail'),
    art = join(temporary, 'art');
  const staff =
    kind === 'staff-console'
      ? { NOCTA_TEST_STAFF_FIXTURES: join(temporary, 'staff.json') }
      : {};
  await mkdir(mail, { mode: 0o700 });
  await mkdir(art, { mode: 0o700 });
  let server,
    tests,
    exited = false,
    serverError,
    diagnostics = '';
  const stop = () => {
    if (tests) tests.kill('SIGTERM');
    if (server && !exited) server.kill('SIGTERM');
  };
  process.once('SIGINT', stop);
  process.once('SIGTERM', stop);
  try {
    if (
      [
        'discovery',
        'track',
        'playback',
        'library',
        'social',
        'notifications',
        'safety-center',
      ].includes(kind)
    )
      await rasterizeFixtures(art);
    server = spawn(
      join(root, '.venv/bin/python'),
      [
        'scripts/frontend_integration.py',
        '--kind',
        kind,
        '--port',
        String(port),
      ],
      {
        cwd: root,
        env: {
          ...process.env,
          ...staff,
          NOCTA_TEST_MAIL_DIR: mail,
          NOCTA_TEST_ART_DIR: art,
        },
        stdio: ['ignore', 'ignore', 'pipe'],
      },
    );
    server.once('error', (error) => {
      serverError = error;
      exited = true;
    });
    server.once('exit', () => {
      exited = true;
    });
    server.stderr.on('data', (chunk) => {
      diagnostics = (diagnostics + chunk.toString()).slice(-5000);
    });
    const origin = `http://127.0.0.1:${port}`;
    let ready = false;
    for (let attempt = 0; attempt < 240; attempt++) {
      if (exited)
        throw new Error(
          `Integration server exited: ${serverError?.message || diagnostics}`,
        );
      try {
        const response = await fetch(`${origin}/api/v1/health/ready/`, {
          signal: AbortSignal.timeout(1000),
        });
        if (response.ok) {
          ready = true;
          break;
        }
      } catch {
        /* Wait for migrations and readiness. */
      }
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    if (!ready)
      throw new Error(
        `Integration server did not become ready: ${diagnostics}`,
      );
    tests = spawn(
      process.execPath,
      [
        join(frontend, 'node_modules/@playwright/test/cli.js'),
        'test',
        '-c',
        config,
        ...(kind === 'staff-console' ? process.argv.slice(2) : []),
      ],
      {
        cwd: frontend,
        env: {
          ...process.env,
          ...staff,
          NOCTA_TEST_API_ORIGIN: origin,
          NOCTA_TEST_MAIL_DIR: mail,
        },
        stdio: 'inherit',
      },
    );
    process.exitCode = await new Promise((resolve, reject) => {
      tests.once('exit', (code) => resolve(code ?? 1));
      tests.once('error', reject);
    });
  } finally {
    stop();
    if (server && !exited)
      await new Promise((resolve) => server.once('exit', resolve));
    process.removeListener('SIGINT', stop);
    process.removeListener('SIGTERM', stop);
    await rm(temporary, { recursive: true, force: true });
  }
}

async function runCreatorIntegration({ port, config }) {
  const execFile = promisify(execFileCallback);
  const temporary = await mkdtemp(join(tmpdir(), 'nocta-creator-'));
  const suffix = temporary.split('-').at(-1).toLowerCase();
  const names = {
    db: `nocta-creator-db-${suffix}`,
    web: `nocta-creator-web-${suffix}`,
    worker: `nocta-creator-worker-${suffix}`,
    volume: `nocta-creator-media-${suffix}`,
  };
  const image = 'nocta-creator-test:ci';
  const run = async (args) =>
    execFile('docker', args, { cwd: root, maxBuffer: 4 * 1024 * 1024 });
  await requireFreePort(port);
  try {
    const art = join(temporary, 'art');
    await mkdir(art);
    await rasterizeFixtures(art);
    const build = spawn(
      'docker',
      [
        'build',
        '--secret',
        'id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt',
        '--target',
        'ci',
        '-t',
        image,
        '.',
      ],
      { cwd: root, stdio: ['ignore', 'ignore', 'pipe'] },
    );
    let diagnostics = '';
    build.stderr.on(
      'data',
      (data) => (diagnostics = (diagnostics + data).slice(-5000)),
    );
    const code = await new Promise((resolve, reject) => {
      build.on('exit', resolve);
      build.on('error', reject);
    });
    if (code) throw new Error(`Creator image build failed: ${diagnostics}`);
    await run([
      'run',
      '-d',
      '--name',
      names.db,
      '-e',
      'POSTGRES_HOST_AUTH_METHOD=trust',
      '-e',
      'POSTGRES_USER=nocta',
      '-e',
      'POSTGRES_DB=nocta',
      '-p',
      `127.0.0.1:${port}:${port}`,
      'postgres:17-alpine',
    ]);
    let ready = false;
    for (let i = 0; i < 120; i++) {
      try {
        await run(['exec', names.db, 'pg_isready', '-U', 'nocta']);
        ready = true;
        break;
      } catch {
        await new Promise((resolve) => setTimeout(resolve, 250));
      }
    }
    if (!ready)
      throw new Error('Disposable creator PostgreSQL did not become ready.');
    await run(['volume', 'create', names.volume]);
    const common = [
      '--read-only',
      '--cap-drop',
      'ALL',
      '--security-opt',
      'no-new-privileges:true',
      '--security-opt',
      `seccomp=${join(root, 'deploy/media-worker-seccomp.json')}`,
      '--tmpfs',
      '/tmp:mode=1777',
      '--network',
      `container:${names.db}`,
      '--mount',
      `type=volume,source=${names.volume},target=/app/var/media`,
      '-e',
      'DJANGO_SETTINGS_MODULE=nocta.settings.test',
      '-e',
      'POSTGRES_HOST=127.0.0.1',
      '-e',
      'POSTGRES_PORT=5432',
      '-e',
      'POSTGRES_USER=nocta',
      '-e',
      'POSTGRES_PASSWORD=',
    ];
    if (process.env.NOCTA_APPARMOR_PROFILE)
      common.push(
        '--security-opt',
        `apparmor=${process.env.NOCTA_APPARMOR_PROFILE}`,
      );
    await run([
      'run',
      '-d',
      '--name',
      names.web,
      ...common,
      '--mount',
      `type=bind,source=${art},target=/fixtures/art,readonly`,
      '-e',
      'POSTGRES_DB=nocta',
      '-e',
      'NOCTA_TEST_ART_DIR=/fixtures/art',
      '-e',
      'NOCTA_TEST_MAIL_DIR=/tmp/mail',
      '-e',
      'NOCTA_TEST_CREATOR_INFO=/app/var/media/creator-run.json',
      image,
      'python',
      'scripts/frontend_integration.py',
      '--kind',
      'creator-studio',
      '--port',
      String(port),
    ]);
    for (let i = 0; i < 240; i++) {
      try {
        const response = await fetch(
          `http://127.0.0.1:${port}/api/v1/health/ready/`,
          { signal: AbortSignal.timeout(1000) },
        );
        if (response.ok) {
          ready = true;
          break;
        }
      } catch {
        // Readiness can precede Django startup.
      }
      ready = false;
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    if (!ready) {
      const logs = await run(['logs', names.web]);
      throw new Error(`Creator API did not become ready: ${logs.stderr}`);
    }
    const info = JSON.parse(
      (await run(['exec', names.web, 'cat', '/app/var/media/creator-run.json']))
        .stdout,
    );
    if (!info.database.startsWith('test_nocta_creator-studio_'))
      throw new Error('Unsafe creator database name.');
    await run([
      'run',
      '-d',
      '--name',
      names.worker,
      ...common,
      '--memory',
      '512m',
      '--cpus',
      '1',
      '-e',
      `POSTGRES_DB=${info.database}`,
      '-e',
      `NOCTA_MEDIA_ROOT=${info.media}`,
      image,
      'python',
      'manage.py',
      'process_audio',
    ]);
    const tests = spawn(
      process.execPath,
      [
        join(frontend, 'node_modules/@playwright/test/cli.js'),
        'test',
        '-c',
        config,
        ...process.argv.slice(2),
      ],
      {
        cwd: frontend,
        env: {
          ...process.env,
          NOCTA_TEST_API_ORIGIN: `http://127.0.0.1:${port}`,
          NOCTA_TEST_CREATOR_WEB: names.web,
          NOCTA_TEST_CREATOR_WORKER: names.worker,
          NOCTA_TEST_CREATOR_MEDIA: info.media,
          NOCTA_TEST_CREATOR_DATABASE: info.database,
        },
        stdio: 'inherit',
      },
    );
    process.exitCode = await new Promise((resolve, reject) => {
      tests.on('exit', (code) => resolve(code ?? 1));
      tests.on('error', reject);
    });
  } finally {
    for (const name of [names.worker, names.web, names.db])
      await run(['rm', '-f', '-v', name]).catch(() => {});
    await run(['volume', 'rm', names.volume]).catch(() => {});
    await rm(temporary, { recursive: true, force: true });
  }
}
