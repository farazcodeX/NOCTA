import { test, expect } from '@playwright/test';
import { readdir, readFile } from 'node:fs/promises';
import AxeBuilder from '@axe-core/playwright';
const mailbox = process.env.NOCTA_TEST_MAIL_DIR || '/tmp/nocta-m2-mail';
test('real Django account lifecycle, verification, recovery, reload and revocation', async ({
  page,
}) => {
  test.setTimeout(90_000);
  const username = `m2_${Date.now()}`;
  const email = `${username}@example.test`;
  const password = 'Night-music-4829!long';
  async function token(action) {
    let received;
    await expect
      .poll(async () => {
        const names = await readdir(mailbox);
        for (const name of names) {
          const message = await readFile(`${mailbox}/${name}`, 'utf8');
          if (message.includes(`To: ${email}`) && message.includes(action)) {
            received = message.match(/NOCTA API: ([A-Za-z0-9_-]{64})\b/)?.[1];
            if (received) return true;
          }
        }
        return false;
      })
      .toBe(true);
    return received;
  }
  async function signIn(secret = password) {
    await page.goto('/auth/sign-in');
    await page.getByLabel('Username', { exact: true }).fill(username);
    await page.getByLabel('Password', { exact: true }).fill(secret);
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  }
  await page.goto('/account');
  await expect(page).toHaveURL(/auth\/sign-in/);
  await page.goto('/auth/register');
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByLabel('Username', { exact: true })).toHaveAttribute(
    'aria-invalid',
    'true',
  );
  await page.getByLabel('Username', { exact: true }).fill(username);
  await page.getByLabel('Email', { exact: true }).fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByLabel('Confirm password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page).toHaveURL(/auth\/verify/);
  await page.getByLabel('Email for verification').fill(email);
  await page.getByRole('button', { name: 'Send verification email' }).click();
  await expect(page.getByRole('alert')).toContainText('If eligible');
  await expect(page.getByRole('button', { name: /Resend in/ })).toBeDisabled();
  // Confirmation remains available while resend is cooling down.
  await page.getByLabel('Email token', { exact: true }).fill('x'.repeat(64));
  await page.getByRole('button', { name: 'Verify email' }).click();
  await expect(page.getByRole('alert')).toContainText(
    'invalid, expired or already used',
  );
  const verifyToken = await token('Verify your email using');
  await page.getByLabel('Email token', { exact: true }).fill(verifyToken);
  await page.getByRole('button', { name: 'Verify email' }).click();
  await expect(
    page.getByRole('status').filter({ hasText: 'Email verified' }),
  ).toBeVisible();
  const reusedVerification = await page.request.post(
    '/api/v1/auth/verification/confirm/',
    { data: { token: verifyToken } },
  );
  expect(reusedVerification.status()).toBe(400);
  await signIn('incorrect-password');
  await expect(page.getByRole('alert')).toContainText('Sign-in failed');
  const firstLogin = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/auth/login/') &&
      response.status() === 200,
  );
  await signIn();
  const originalPair = await (await firstLogin).json();
  await expect(
    page.getByRole('heading', { name: `Welcome, ${username}.` }),
  ).toBeVisible();
  await expect(page.getByText('Email verified', { exact: true })).toBeVisible();
  // Wait for this real test access token to expire, then let the real client rotate it.
  const expiry = JSON.parse(
    Buffer.from(originalPair.access.split('.')[1], 'base64url').toString(),
  ).exp;
  await expect
    .poll(() => Date.now() >= expiry * 1000 + 50, { timeout: 20_000 })
    .toBe(true);
  await page
    .getByRole('navigation', { name: 'Main navigation' })
    .getByRole('link', { name: 'Home', exact: true })
    .click();
  const rotated = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/auth/refresh/') &&
      response.status() === 200,
  );
  await page
    .getByRole('link', { name: 'Account', exact: true })
    .first()
    .click();
  const nextPair = await (await rotated).json();
  expect(nextPair.refresh !== originalPair.refresh).toBe(true);
  const reused = await page.request.post('/api/v1/auth/refresh/', {
    data: { refresh: originalPair.refresh },
  });
  expect(reused.status()).toBe(401);
  await expect(
    page.getByRole('heading', { name: `Welcome, ${username}.` }),
  ).toBeVisible();
  await page.reload();
  await expect(page).toHaveURL(/auth\/sign-in/);
  expect(
    await page.evaluate(() => ({
      preferences: Object.entries(localStorage).sort(([a], [b]) =>
        a.localeCompare(b),
      ),
      sessionEntries: sessionStorage.length,
    })),
  ).toEqual({
    preferences: [
      ['nocta-appearance', 'system'],
      ['nocta-opaque', 'false'],
    ],
    sessionEntries: 0,
  });
  await signIn();
  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/auth\/sign-in/);
  await page.goto('/account');
  await expect(page).toHaveURL(/auth\/sign-in/);
  await page.goto('/auth/forgot-password');
  await page.getByLabel('Email', { exact: true }).fill(email);
  await page.getByRole('button', { name: 'Send recovery email' }).click();
  await expect(
    page.getByRole('status').filter({ hasText: 'If eligible' }),
  ).toBeVisible();
  await page.goto('/auth/reset-password');
  await page
    .getByLabel('Email token', { exact: true })
    .fill(await token('Reset your password using'));
  await page.getByLabel('Password', { exact: true }).fill(password + 'new');
  await page
    .getByLabel('Confirm password', { exact: true })
    .fill(password + 'new');
  await page.getByRole('button', { name: 'Reset password' }).click();
  await expect(
    page.getByRole('status').filter({ hasText: 'Password reset' }),
  ).toBeVisible();
  await signIn(password + 'new');
  await expect(
    page.getByRole('heading', { name: `Welcome, ${username}.` }),
  ).toBeVisible();
});
for (const width of [375, 393, 768, 1440]) {
  test(`account access accessibility and layout at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/auth/register');
    await page.emulateMedia({ reducedMotion: 'reduce' });
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.getByLabel('Password', { exact: true }).fill('not-stored');
    await page
      .getByRole('button', { name: 'Show password', exact: true })
      .click();
    await expect(page.getByLabel('Password', { exact: true })).toHaveAttribute(
      'type',
      'text',
    );
    await page
      .getByRole('button', { name: 'Create account' })
      .scrollIntoViewIfNeeded();
    const submit = page.getByRole('button', { name: 'Create account' });
    await submit.evaluate((button) =>
      button.scrollIntoView({ block: 'center' }),
    );
    await expect(submit).toBeInViewport();
    expect(
      await submit.evaluate((button) => {
        const box = button.getBoundingClientRect();
        return (
          document.elementFromPoint(
            box.x + box.width / 2,
            box.y + box.height / 2,
          ) === button
        );
      }),
    ).toBe(true);
    await page.screenshot({
      path: `/tmp/nocta-m2-auth-${width}.png`,
      fullPage: true,
    });
  });
}
