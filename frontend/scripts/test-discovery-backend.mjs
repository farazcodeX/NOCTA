// Integration-only fixtures in a disposable PostgreSQL database, never application demo data.
import { spawn } from 'node:child_process';
import { resolve, join } from 'node:path';
import { fileURLToPath } from 'node:url';
const frontend = resolve(fileURLToPath(new URL('..', import.meta.url)));
const root = resolve(frontend, '..');
const server = spawn(
  join(root, '.venv/bin/python'),
  [
    '-c',
    `
import os, uuid, signal
from pathlib import Path
from nocta.config import load_local_env
load_local_env(Path('.env'))
os.environ['DJANGO_SETTINGS_MODULE']='nocta.settings.test'
import django
django.setup()
from django.conf import settings
settings.ALLOWED_HOSTS=['127.0.0.1','localhost','testserver']
settings.DATABASES['default'].setdefault('TEST',{})['NAME']='test_nocta_m3_'+uuid.uuid4().hex[:10]
settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']={k:'10000/hour' for k in settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']}
from django.test.utils import setup_databases, teardown_databases
from django.core.management import execute_from_command_line
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.catalog.models import Track, Playlist
from apps.audio.models import AudioAsset
from tempfile import TemporaryDirectory
state=setup_databases(verbosity=0,interactive=False)
def stop(*args): raise KeyboardInterrupt
signal.signal(signal.SIGTERM,stop)
try:
 with TemporaryDirectory(prefix='nocta-m3-media-') as media:
  settings.MEDIA_ROOT=Path(media)
  User=get_user_model()
  owner=User.objects.create_user(username='m3_composer',email='composer@example.test',password='Night-music-4829!long',verified=True,biography='Aurora ambient composer')
  owner.avatar='avatars/missing-test.png'
  owner.save(update_fields=['avatar'])
  guest=User.objects.create_user(username='m3_guest_'+('x'*100),email='guest@example.test',verified=True)
  User.objects.create_user(username='m3_listener',email='listener@example.test',password='Night-music-4829!long')
  for index in range(15):
   track=Track.objects.create(owner=owner,title=('M3 Aurora '+('long title '*15)) if index==13 else 'M3 Aurora '+str(index).zfill(2),description='Night textures',genre='ambient' if index<14 else 'jazz',tags=['night'],visibility='public',status='published',published_at=timezone.now())
   track.artists.add(owner)
   if index==14:
    track.artists.add(guest)
    track.artwork='track-artwork/missing-test.png'
    track.save(update_fields=['artwork'])
   AudioAsset.objects.create(track=track,original_key='test-only',playback_key='test-only',original_bytes=1,reserved_bytes=1,duration=100,codec='mp3',sample_rate=44100,state='ready')
  Track.objects.create(owner=owner,title='M3 Private Secret',visibility='private')
  Playlist.objects.create(owner=owner,title='M3 Aurora Collection',description='Night music',visibility='public')
  execute_from_command_line(['manage.py','runserver','127.0.0.1:8003','--noreload'])
finally:
 teardown_databases(state,verbosity=0)
`,
  ],
  { cwd: root, env: process.env, stdio: ['ignore', 'ignore', 'pipe'] },
);
let exited = false,
  diagnostics = '';
server.stderr.on('data', (chunk) => {
  diagnostics = (diagnostics + chunk.toString()).slice(-5000);
});
server.on('exit', () => {
  exited = true;
});
try {
  let ready = false;
  for (let attempt = 0; attempt < 120; attempt++) {
    if (exited)
      throw new Error(`Integration Django process exited: ${diagnostics}`);
    try {
      const response = await fetch(
        'http://127.0.0.1:8003/api/v1/health/ready/',
      );
      if (response.ok) {
        ready = true;
        break;
      }
    } catch {
      /* Wait for migrations and startup. */
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  if (!ready)
    throw new Error(
      'Disposable discovery database/server did not become ready.',
    );
  const tests = spawn(
    'npx',
    ['playwright', 'test', '-c', 'playwright.discovery.config.js'],
    {
      cwd: frontend,
      env: { ...process.env, NOCTA_TEST_API_ORIGIN: 'http://127.0.0.1:8003' },
      stdio: 'inherit',
    },
  );
  process.exitCode = await new Promise((resolve, reject) => {
    tests.on('exit', (code) => resolve(code ?? 1));
    tests.on('error', reject);
  });
} finally {
  if (!exited) {
    server.kill('SIGTERM');
    await new Promise((resolve) => server.once('exit', resolve));
  }
}
