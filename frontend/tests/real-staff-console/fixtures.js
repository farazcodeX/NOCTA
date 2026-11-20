import { readFileSync } from 'node:fs';
import { createHmac } from 'node:crypto';
import { setTimeout } from 'node:timers/promises';
import { expect } from '@playwright/test';

export const fixtures = JSON.parse(
  readFileSync(process.env.NOCTA_TEST_STAFF_FIXTURES, 'utf8'),
);

export async function currentCode(user) {
  const { secret, digits, step } = fixtures.devices[user];
  if (Date.now() % (step * 1000) > (step - 3) * 1000) await setTimeout(3100);
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 1000 / step)));
  const hmac = createHmac('sha1', Buffer.from(secret, 'hex'))
    .update(counter)
    .digest();
  return String(
    (hmac.readUInt32BE(hmac.at(-1) & 15) & 0x7fffffff) % 10 ** digits,
  ).padStart(digits, '0');
}

export async function request(page, operation, options) {
  return page.evaluate(
    async ({ operation, options }) => {
      const { getApi } = await import('/src/services/api.js');
      try {
        return { data: await getApi()(operation, options) };
      } catch (error) {
        return { status: error.status, code: error.code };
      }
    },
    { operation, options },
  );
}

export async function visit(page, path) {
  await page.evaluate((target) => {
    history.pushState({}, '', target);
    dispatchEvent(new PopStateEvent('popstate'));
  }, path);
  await expect(page).toHaveURL((url) => url.pathname === path);
}

export async function login(page, user, path = '/staff') {
  await page.goto(`/auth/sign-in?returnTo=${encodeURIComponent(path)}`);
  await page.getByLabel('Username', { exact: true }).fill(`m11_${user}`);
  await page.getByLabel('Password', { exact: true }).fill(fixtures.password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL((url) => url.pathname === path);
}

export async function verify(page, user, code) {
  await page.getByLabel('Device identifier').fill(fixtures.devices[user].id);
  await page.getByLabel('Password', { exact: true }).fill(fixtures.password);
  await page
    .getByLabel('Verification code')
    .fill(code ?? (await currentCode(user)));
  await page.getByRole('button', { name: 'Verify staff access' }).click();
}

export async function enter(page, user, path = '/staff') {
  await login(page, user, path);
  await verify(page, user);
  await expect(
    page.getByRole('navigation', { name: 'Staff console' }),
  ).toBeVisible();
}

export async function dialog(page, label) {
  await page.getByRole('button', { name: label, exact: true }).click();
  return page.getByRole('dialog');
}

export async function review(box) {
  await box.getByRole('button', { name: 'Review action' }).click();
  await expect(
    box.getByRole('heading', { name: 'Review before confirming' }),
  ).toBeVisible();
}

export async function commit(page, box) {
  await box.getByRole('button', { name: 'Confirm action' }).click();
  await expect(
    page.getByText('The server confirmed the action.'),
  ).toBeVisible();
  await expect(box).toHaveCount(0);
}

export async function decision(
  page,
  kind,
  state,
  note = 'Synthetic review decision',
) {
  const box = await dialog(page, `Record ${kind} decision`);
  await box
    .getByRole('combobox', { name: 'Decision', exact: true })
    .selectOption(state);
  await box.getByLabel('Internal note').fill(note);
  return box;
}

export function record(operation, id) {
  return [operation, { parameters: { id } }];
}
