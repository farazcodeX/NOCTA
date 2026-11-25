import { expect, test } from '@playwright/test';

test('a failed deferred route keeps navigation and the player mounted', async ({
  page,
}) => {
  await page.goto('http://127.0.0.1:4173/');
  const library = page.getByRole('link', { name: 'Library', exact: true });
  await expect(library).toBeVisible();
  const audio = await page.locator('audio').elementHandle();

  let rejectChunk;
  const pending = new Promise((resolve) => {
    rejectChunk = resolve;
  });
  await page.route('**/assets/Library-*.js', async (route) => {
    await pending;
    await route.abort();
  });
  await library.focus();
  await expect(library).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('main')).toHaveAttribute('aria-busy', 'true');
  await expect(
    page.getByRole('status').filter({ hasText: 'Loading page' }),
  ).toBeAttached();
  rejectChunk();
  await expect(page.getByText('Unable to open this page')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Reload page' })).toBeVisible();
  await page.getByRole('link', { name: 'Back to home' }).click();
  await expect(page.getByRole('main')).toHaveAttribute('aria-busy', 'false');
  expect(
    await audio.evaluate((node) => node === document.querySelector('audio')),
  ).toBe(true);
});

test('direct protected links still preserve the sign-in destination', async ({
  page,
}) => {
  await page.goto('http://127.0.0.1:4173/studio/tracks?filter=draft');
  await expect(
    page.getByRole('heading', { name: 'Welcome back.', exact: true }),
  ).toBeVisible();
  expect(new URL(page.url()).searchParams.get('returnTo')).toBe(
    '/studio/tracks?filter=draft',
  );
});
