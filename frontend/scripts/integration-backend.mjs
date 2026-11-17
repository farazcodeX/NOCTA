// Shared lifecycle extracted from the existing M2/M3 runners. Never uses the development DB.
import { spawn } from 'node:child_process';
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
  await requireFreePort(port);
  const temporary = await mkdtemp(join(tmpdir(), 'nocta-integration-'));
  const mail = join(temporary, 'mail'),
    art = join(temporary, 'art');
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
      ],
      {
        cwd: frontend,
        env: {
          ...process.env,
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
