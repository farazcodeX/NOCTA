// Local integration only: uses the development database, real Django APIs and a private mail sink.
import { spawn } from 'node:child_process';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const frontend = resolve(fileURLToPath(new URL('..', import.meta.url)));
const root = resolve(frontend, '..');
const mail = await mkdtemp(join(tmpdir(), 'nocta-auth-mail-'));
const server = spawn(
  join(root, '.venv/bin/python'),
  [
    '-c',
    `
import os
os.environ['DJANGO_SETTINGS_MODULE']='nocta.settings.development'
import nocta.settings.development as settings
settings.EMAIL_BACKEND='django.core.mail.backends.filebased.EmailBackend'
settings.EMAIL_FILE_PATH=os.environ['NOCTA_TEST_MAIL_DIR']
settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']={key:'10000/hour' for key in settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']}
from django.core.management import execute_from_command_line
execute_from_command_line(['manage.py','runserver','127.0.0.1:8002','--noreload'])
`,
  ],
  {
    cwd: root,
    env: { ...process.env, NOCTA_TEST_MAIL_DIR: mail },
    stdio: ['ignore', 'ignore', 'ignore'],
  },
);
let exited = false;
server.on('exit', () => {
  exited = true;
});
try {
  let ready = false;
  for (let attempt = 0; attempt < 60; attempt++) {
    if (exited)
      throw new Error(
        'Django integration server exited. Check local database setup.',
      );
    try {
      const response = await fetch(
        'http://127.0.0.1:8002/api/v1/health/ready/',
      );
      if (response.ok) {
        ready = true;
        break;
      }
    } catch {
      /* Wait for local startup. */
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  if (!ready)
    throw new Error('Django integration server did not become ready.');
  const tests = spawn(
    'npx',
    ['playwright', 'test', '-c', 'playwright.auth.config.js'],
    {
      cwd: frontend,
      env: {
        ...process.env,
        NOCTA_TEST_API_ORIGIN: 'http://127.0.0.1:8002',
        NOCTA_TEST_MAIL_DIR: mail,
      },
      stdio: 'inherit',
    },
  );
  process.exitCode = await new Promise((resolve, reject) => {
    tests.on('exit', (code) => resolve(code ?? 1));
    tests.on('error', reject);
  });
} finally {
  server.kill('SIGTERM');
  await new Promise((resolve) => {
    if (exited) resolve();
    else server.once('exit', resolve);
  });
  await rm(mail, { recursive: true, force: true });
}
