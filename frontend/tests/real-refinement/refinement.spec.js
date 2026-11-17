import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
const phase = process.env.NOCTA_REFINEMENT_PHASE;
const root = 'docs/screenshots/m7-design-refinement';
const track = '44444444-4444-4444-8444-000000000001';
async function api(page, operation, options = {}) {
  return page.evaluate(
    async ({ operation, options }) => {
      const { authClient } = await import('/src/authentication/client.js');
      return authClient().request(operation, options);
    },
    { operation, options },
  );
}
async function visit(page, path) {
  await page.evaluate((path) => {
    history.pushState({}, '', path);
    dispatchEvent(new PopStateEvent('popstate'));
  }, path);
  await expect(page.locator('main h1')).toBeVisible();
  await page.waitForLoadState('networkidle');
  await expect(page.locator('main .placeholder')).toHaveCount(0);
  if (path.startsWith('/profiles/m3_composer'))
    await expect(
      page.getByRole('button', { name: 'Following @m3_composer', exact: true }),
    ).toBeEnabled();
  await page.mouse.move(0, 0);
  await page.evaluate(() => {
    window.scrollTo(0, 0);
    document.activeElement?.blur();
  });
}
async function capture(page, prefix, name) {
  if (!['before', 'after'].includes(phase)) return;
  await page.screenshot({
    path: `${root}/${phase}/${prefix}-${name}-glass.png`,
  });
  await page.evaluate(() => (document.documentElement.dataset.opaque = 'true'));
  await expect
    .poll(() =>
      page
        .locator('.floating-nav')
        .evaluate((node) => getComputedStyle(node).backdropFilter),
    )
    .toBe('none');
  await page.screenshot({
    path: `${root}/${phase}/${prefix}-${name}-opaque.png`,
  });
  await page.evaluate(
    () => (document.documentElement.dataset.opaque = 'false'),
  );
}
for (const width of [375, 768, 1440])
  for (const theme of ['dark', 'light'])
    test(`website reference coverage ${width}px ${theme}`, async ({ page }) => {
      await page.addInitScript((theme) => {
        localStorage.setItem('nocta-appearance', theme);
        localStorage.setItem('nocta-opaque', 'false');
      }, theme);
      await page.setViewportSize({ width, height: 960 });
      await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
      await page.goto('/auth/sign-in?returnTo=%2Fprofiles%2Fm3_composer');
      await page.getByLabel('Username', { exact: true }).fill('m3_listener');
      await page
        .getByLabel('Password', { exact: true })
        .fill('Night-music-4829!long');
      await page.getByRole('button', { name: 'Sign in', exact: true }).click();
      await expect(
        page.getByRole('heading', { name: 'Mira Vale', level: 1 }),
      ).toBeVisible();
      await api(page, 'users_follow_destroy', {
        parameters: { username: 'm3_composer' },
      });
      await api(page, 'users_follow_update', {
        parameters: { username: 'm3_composer' },
      });
      await api(page, 'tracks_like_update', { parameters: { id: track } });
      const playlist = await api(page, 'playlists_create', {
        payload: {
          title: `Evening collection ${width} ${theme}`,
          description: 'A quiet place for late listening.',
          visibility: 'private',
        },
      });
      await api(page, 'playlists_items_create', {
        parameters: { id: playlist.id },
        payload: { revision: 0, track },
      });
      // Credentials are intentionally memory-only; remount through the router
      // to refetch the authoritative profile without losing the session.
      await visit(page, '/account');
      await visit(page, '/profiles/m3_composer');
      await expect(
        page.getByRole('button', {
          name: 'Following @m3_composer',
          exact: true,
        }),
      ).toBeVisible();
      const prefix = `${width}-${theme}`;
      const routes = [
        ['profile', '/profiles/m3_composer'],
        ['followers', '/profiles/m3_composer?section=followers'],
        ['following', '/profiles/m3_composer?section=following'],
        ['activity', '/profiles/m3_composer?section=activity'],
        ['feed', '/feed'],
        ['home', '/'],
        ['discover', '/discover'],
        ['search', '/search?q=Midnight&type=track'],
        ['track', `/track/${track}`],
        ['library', '/library'],
        ['playlist', `/playlists/${playlist.id}`],
        ['account', '/account'],
      ];
      for (const [name, path] of routes) {
        await visit(page, path);
        expect(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
          name,
        ).toBe(true);
        await capture(page, prefix, name);
      }
      await page
        .getByRole('button', { name: 'Appearance and settings' })
        .click();
      await capture(page, prefix, 'appearance');
      await page.keyboard.press('Escape');
      await visit(page, `/track/${track}`);
      await page
        .getByRole('button', { name: 'Play Midnight Run', exact: true })
        .click();
      await expect
        .poll(() =>
          page
            .locator('audio')
            .evaluate((node) => !node.paused && node.currentTime > 0),
        )
        .toBe(true);
      await capture(page, prefix, 'player');
      await page
        .getByRole('button', { name: 'Open queue', exact: true })
        .first()
        .click();
      await expect(page.getByRole('dialog', { name: 'Queue' })).toBeVisible();
      await capture(page, prefix, 'queue');
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
      await page.keyboard.press('Escape');
      await expect(
        page.getByRole('dialog', { name: 'Queue' }),
      ).not.toBeVisible();
      await visit(page, '/library');
      await page
        .getByRole('button', { name: 'Create playlist', exact: true })
        .click();
      await expect(
        page.getByRole('dialog', { name: 'Create playlist' }),
      ).toBeVisible();
      await capture(page, prefix, 'create-playlist');
      await page.keyboard.press('Escape');
      await api(page, 'auth_logout_current_create');
      await page.evaluate(async () => {
        const { session } = await import('/src/authentication/session.js');
        session.forget();
      });
      for (const [name, path] of [
        ['sign-in', '/auth/sign-in'],
        ['register', '/auth/register'],
        ['verify', '/auth/verify'],
        ['forgot-password', '/auth/forgot-password'],
        ['reset-password', '/auth/reset-password'],
      ]) {
        await visit(page, path);
        await capture(page, prefix, name);
      }
    });
