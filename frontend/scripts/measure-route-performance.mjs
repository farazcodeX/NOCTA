import { chromium } from '@playwright/test';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
const dir = resolve(process.argv[2] ?? 'dist');
await readFile(join(dir, 'index.html'));
const server = createServer(async (req, res) => {
  const pathname = new URL(req.url, 'http://127.0.0.1').pathname;
  const asset = pathname.startsWith('/assets/');
  if (!asset && pathname !== '/index.html' && pathname.includes('.')) {
    res.writeHead(404).end();
    return;
  }
  const type = pathname.endsWith('.js')
    ? 'text/javascript'
    : pathname.endsWith('.css')
      ? 'text/css'
      : 'text/html';
  try {
    const content = await readFile(join(dir, asset ? pathname : 'index.html'));
    res.writeHead(200, { 'Content-Type': type }).end(content);
  } catch {
    res.writeHead(404).end();
  }
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const origin = 'http://127.0.0.1:' + server.address().port;
const id = '44444444-4444-4444-8444-000000000001';
const track = {
  id,
  title: 'Fixture track',
  owner: id,
  visibility: 'public',
  status: 'published',
  audio_state: 'ready',
  duration: 120,
  artist_details: [],
  tags: [],
  tracks: [],
  can_edit_items: true,
};
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_EXECUTABLE_PATH,
});
try {
  for (const width of [375, 768, 1440]) {
    const context = await browser.newContext({
      viewport: { width, height: 900 },
      reducedMotion: 'reduce',
    });
    const page = await context.newPage();
    if (process.env.NOCTA_PERF_THROTTLE === '1') {
      const cdp = await context.newCDPSession(page);
      await cdp.send('Network.enable');
      await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
      await cdp.send('Network.emulateNetworkConditions', {
        offline: false,
        latency: 80,
        downloadThroughput: 250000,
        uploadThroughput: 125000,
      });
      await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
    }
    await page.addInitScript(() => {
      window.metrics = { lcp: 0, cls: 0, long: 0 };
      for (const [type, key] of [
        ['largest-contentful-paint', 'lcp'],
        ['layout-shift', 'cls'],
        ['longtask', 'long'],
      ]) {
        new PerformanceObserver((list) => {
          for (const e of list.getEntries()) {
            if (key === 'lcp') window.metrics[key] = e.startTime;
            if (key === 'cls' && !e.hadRecentInput)
              window.metrics[key] += e.value;
            if (key === 'long') window.metrics[key] += 1;
          }
        }).observe({ type, buffered: true });
      }
    });
    let apis = [];
    await page.route('**/api/v1/**', async (route) => {
      const path = new URL(route.request().url()).pathname;
      apis.push(path);
      let json = { count: 0, results: [], next: null, previous: null };
      if (path.endsWith('/auth/login/'))
        json = { access: 'test', refresh: 'test' };
      else if (path.endsWith('/me/'))
        json = {
          id,
          username: 'tester',
          email: 'test@example.test',
          verified: true,
        };
      else if (path.includes('notification-preferences'))
        json = { social: true, music: true };
      else if (path === `/api/v1/tracks/${id}/`) json = track;
      else if (path === `/api/v1/playlists/${id}/`)
        json = { ...track, title: 'Fixture playlist' };
      await route.fulfill({ json });
    });
    const paths = [
      ['/', 'Good evening|Home'],
      ['/discover', 'Discover'],
      [`/track/${id}`, 'Fixture track'],
      [`/playlists/${id}`, 'Fixture playlist'],
      ['/account', 'Welcome'],
      ['/library', 'Library'],
      ['/notifications', 'Notifications'],
      ['/studio', 'Creator Studio'],
      ['/safety', 'Safety Center'],
      ['/staff', 'Staff access'],
    ];
    for (let i = 0; i < paths.length; i++) {
      const [path, title] = paths[i];
      if (i === 4) {
        await page.goto(origin + '/auth/sign-in');
        await page.getByLabel('Username', { exact: true }).fill('tester');
        await page.getByLabel('Password', { exact: true }).fill('testpassword');
        await page
          .getByRole('button', { name: 'Sign in', exact: true })
          .click();
        await page.waitForURL('**/account');
      }
      apis = [];
      const started = performance.now();
      if (i < 4)
        await page.goto(origin + path, { waitUntil: 'domcontentloaded' });
      else
        await page.evaluate((p) => {
          history.pushState({}, '', p);
          dispatchEvent(new PopStateEvent('popstate'));
        }, path);
      await page
        .locator('main h1')
        .filter({ hasText: new RegExp(title, 'i') })
        .waitFor({ timeout: 7000 });
      const ms = Math.round(performance.now() - started);
      const result = await page.evaluate(() => ({
        fcp: Math.round(
          performance.getEntriesByName('first-contentful-paint')[0]
            ?.startTime ?? 0,
        ),
        js: performance
          .getEntriesByType('resource')
          .filter((e) => e.name.endsWith('.js'))
          .reduce((n, e) => n + e.decodedBodySize, 0),
        overflow: document.documentElement.scrollWidth > innerWidth,
        ...window.metrics,
      }));
      console.log(
        JSON.stringify({ width, path, ms, ...result, api: apis.length }),
      );
    }
    await context.close();
  }
} finally {
  await browser.close();
  server.close();
}
