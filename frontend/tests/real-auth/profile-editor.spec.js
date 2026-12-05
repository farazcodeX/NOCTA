import { expect, test } from '@playwright/test';

async function png(page, color) {
  const data = await page.evaluate((fill) => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 16;
    const context = canvas.getContext('2d');
    context.fillStyle = fill;
    context.fillRect(0, 0, 16, 16);
    return canvas.toDataURL('image/png').split(',')[1];
  }, color);
  return Buffer.from(data, 'base64');
}

async function expectColor(locator, color) {
  await expect(locator).toBeVisible();
  await expect
    .poll(() =>
      locator.evaluate((image) => {
        if (!image.complete || !image.naturalWidth) return null;
        const canvas = document.createElement('canvas');
        const context = canvas.getContext('2d');
        context.drawImage(image, 0, 0);
        return Array.from(context.getImageData(0, 0, 1, 1).data);
      }),
    )
    .toEqual(color);
}

test('edit artist profile, replace the avatar, and reload saved visibility', async ({
  page,
}) => {
  const username = `m41_${Date.now()}`;
  const password = 'Profile-fixture-user-864291!';
  const create = await page.request.post('/api/v1/auth/register/', {
    data: { username, email: `${username}@example.test`, password },
  });
  expect(create.status()).toBe(201);

  async function signIn() {
    await page.goto('/auth/sign-in');
    await page.getByLabel('Username', { exact: true }).fill(username);
    await page.getByLabel('Password', { exact: true }).fill(password);
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    await expect(
      page.getByRole('heading', { name: `Welcome, ${username}.` }),
    ).toBeVisible();
  }

  async function openEditor() {
    await page.getByRole('button', { name: 'Edit artist profile' }).click();
    await expect(page.getByLabel('First name')).toBeFocused();
  }

  await signIn();
  await openEditor();
  await page.getByLabel('First name').fill('Neon');
  await page.getByLabel('Last name').fill('Harbor');
  await page.getByLabel('Bio').fill('Music for late trains.');
  await page.getByLabel('Avatar', { exact: true }).setInputFiles({
    name: 'portrait.png',
    mimeType: 'image/png',
    buffer: await png(page, '#ff0000'),
  });
  const preview = page.getByRole('img', { name: 'Avatar preview' });
  await expectColor(preview, [255, 0, 0, 255]);
  await page.getByRole('button', { name: 'Save profile' }).click();
  await expect(page.getByText('Profile saved.')).toBeVisible();
  await page.getByRole('link', { name: 'View public profile' }).click();
  const publicAvatar = page.getByRole('img', {
    name: `Avatar for @${username}`,
  });
  await expect(
    page.getByRole('heading', { name: 'Neon Harbor', exact: true }),
  ).toBeVisible();
  await expect(page.getByText('Music for late trains.')).toBeVisible();
  await expectColor(publicAvatar, [255, 0, 0, 255]);
  const stableUrl = await publicAvatar.getAttribute('src');

  await signIn();
  await page.setViewportSize({ width: 375, height: 812 });
  await openEditor();
  await expect(page.getByLabel('Bio')).toHaveValue('Music for late trains.');
  await page.getByLabel('Avatar', { exact: true }).setInputFiles({
    name: 'portrait.png',
    mimeType: 'image/png',
    buffer: await png(page, '#0000ff'),
  });
  await expectColor(preview, [0, 0, 255, 255]);
  const replaced = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/api/v1/users/${username}/avatar/`) &&
      response.ok(),
  );
  await page.getByRole('button', { name: 'Save profile' }).click();
  await expect(page.getByText('Profile saved.')).toBeVisible();
  await replaced;
  await expectColor(preview, [0, 0, 255, 255]);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);

  await page.getByRole('link', { name: 'View public profile' }).click();
  await expect(publicAvatar).toHaveAttribute('src', stableUrl);
  await expectColor(publicAvatar, [0, 0, 255, 255]);

  await signIn();
  await openEditor();
  await page.getByLabel('Profile visibility').selectOption('private');
  await page.getByRole('button', { name: 'Save profile' }).click();
  await expect(page.getByText('Profile saved.')).toBeVisible();
  await expect(
    page.getByRole('link', { name: 'View public profile' }),
  ).toHaveCount(0);
  expect((await page.request.get(`/api/v1/users/${username}/`)).status()).toBe(
    404,
  );

  await page.reload();
  await signIn();
  await openEditor();
  await expect(page.getByLabel('Profile visibility')).toHaveValue('private');
  await expectColor(preview, [0, 0, 255, 255]);
  await expect(
    page.getByRole('button', { name: 'Sign out', exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole('link', { name: 'Creator Studio', exact: true }),
  ).toBeVisible();
});
