// Compare two frontend servers backed by the same disposable API; no tokens are recorded.
import { chromium } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_EXECUTABLE_PATH || '/usr/bin/chromium',
});
try {
  for (const [stage, origin] of [
    ['before', process.env.NOCTA_BEFORE_ORIGIN],
    ['after', process.env.NOCTA_AFTER_ORIGIN],
  ]) {
    if (!origin) throw new Error('Both comparison origins are required.');
    await mkdir(`docs/screenshots/m5/${stage}`, { recursive: true });
    for (const theme of ['dark', 'light'])
      for (const width of [375, 1440]) {
        const context = await browser.newContext({
          viewport: { width, height: 960 },
          reducedMotion: 'reduce',
          timezoneId: 'UTC',
          locale: 'en-US',
        });
        const page = await context.newPage();
        await page.addInitScript((theme) => {
          localStorage.setItem('nocta-appearance', theme);
          document.documentElement.dataset.theme = theme;
        }, theme);
        for (const [name, path] of [
          ['home', '/'],
          ['discover', '/discover'],
          ['search', '/search?q=Aurora'],
          ['track', '/track/44444444-4444-4444-8444-000000000001'],
          ['account', '/account'],
          ['navigation', '/'],
        ]) {
          await page.goto(new URL(path, origin).href);
          if (name === 'account') {
            await page
              .getByLabel('Username', { exact: true })
              .fill('m3_listener');
            await page
              .getByLabel('Password', { exact: true })
              .fill('Night-music-4829!long');
            await page
              .getByRole('button', { name: 'Sign in', exact: true })
              .click();
            await page
              .getByRole('heading', { name: 'Welcome, m3_listener.' })
              .waitFor();
          } else await page.locator('h1').first().waitFor();
          await page.evaluate(() => document.fonts.ready);
          await page.waitForTimeout(700);
          if (name === 'navigation')
            await page
              .getByRole('button', { name: 'Appearance and settings' })
              .click();
          await page.screenshot({
            path: `docs/screenshots/m5/${stage}/${name}-${theme}-${width}.png`,
          });
        }
        await context.close();
      }
  }
} finally {
  await browser.close();
}
