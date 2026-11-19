import { expect, test } from '@playwright/test';
import {
  currentCode,
  enter,
  fixtures,
  login,
  request,
  verify,
  visit,
} from './fixtures';

test('staff gate, invalid and replayed OTP, session binding and restricted token rejection', async ({
  page,
  browser,
}) => {
  await page.goto('/staff/cases');
  await expect(page).toHaveURL(/auth\/sign-in\?returnTo=/);
  await login(page, 'listener', '/staff/cases');
  expect((await request(page, 'staff_cases_list')).status).toBe(403);
  await expect(
    page.getByRole('heading', { name: 'Staff access' }),
  ).toBeVisible();
  await expect(page.getByRole('link', { name: 'Audit history' })).toHaveCount(
    0,
  );

  await login(page, 'unassigned');
  await verify(page, 'unassigned');
  await expect(page.getByRole('alert')).toContainText(
    'no Staff Console permissions',
  );
  expect((await request(page, 'staff_cases_list')).status).toBe(403);

  await login(page, 'moderator');
  expect(await request(page, 'staff_cases_list')).toMatchObject({
    status: 403,
    code: 'staff_mfa_required',
  });
  const code = await currentCode('moderator');
  await verify(
    page,
    'moderator',
    code.slice(0, -1) + ((Number(code.at(-1)) + 1) % 10),
  );
  await expect(page.getByRole('alert')).toContainText('Verification failed');
  for (const label of ['Device identifier', 'Password', 'Verification code'])
    await expect(page.getByLabel(label, { exact: true })).toHaveValue('');
  // django-otp applies a short throttle after a failed code.
  await page.waitForTimeout(1300);
  const valid = await currentCode('moderator');
  await verify(page, 'moderator', valid);
  await expect(
    page.getByRole('heading', { name: 'Moderation overview' }),
  ).toBeVisible();
  const copy = await browser.newPage();
  await login(copy, 'moderator', '/staff/cases');
  expect((await request(copy, 'staff_cases_list')).code).toBe(
    'staff_mfa_required',
  );
  await verify(copy, 'moderator', valid);
  await expect(copy.getByRole('alert')).toContainText('Verification failed');
  await copy.close();
  expect((await request(page, 'staff_copyright_list')).status).toBe(403);
  await visit(page, '/staff/copyright');
  await expect(
    page.getByRole('heading', { name: 'Permission denied' }),
  ).toBeVisible();

  const response = await page.request.post('/api/v1/review-access/', {
    data: { username: 'm11_suspended', password: fixtures.password },
  });
  expect(response.ok()).toBe(true);
  const { access } = await response.json();
  const headers = { Authorization: `Bearer ${access}` };
  expect(
    (await page.request.get('/api/v1/staff/cases/', { headers })).status(),
  ).toBe(401);
  expect(
    (
      await page.request.post('/api/v1/staff/mfa/', { headers, data: {} })
    ).status(),
  ).toBe(401);
  expect(
    await page.evaluate(() =>
      [...Object.keys(localStorage), ...Object.keys(sessionStorage)].some(
        (key) => /token|staff|mfa/i.test(key),
      ),
    ),
  ).toBe(false);
});

test('MFA expires in the browser and Django, then staff can reverify', async ({
  page,
}) => {
  await enter(page, 'expiry', '/staff/cases');
  await expect(page.getByRole('heading', { name: 'Cases' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Staff access' })).toBeVisible(
    { timeout: 55_000 },
  );
  await expect(page.getByRole('alert')).toContainText('verification expired');
  await expect(page.getByRole('heading', { name: 'Cases' })).toHaveCount(0);
  await expect
    .poll(async () => (await request(page, 'staff_cases_list')).code)
    .toBe('staff_mfa_required');
  await verify(page, 'expiry');
  await expect(page.getByRole('heading', { name: 'Cases' })).toBeVisible();
});

test('server revocation removes staff data and requires ordinary sign-in', async ({
  page,
}) => {
  await enter(page, 'revoked', '/staff/cases');
  expect(
    (await request(page, 'auth_logout_current_create')).status,
  ).toBeUndefined();
  await page
    .getByRole('link', { name: /Case [a-f0-9]/ })
    .first()
    .click();
  await expect(page).toHaveURL(/auth\/sign-in/);
  await expect(page.getByRole('heading', { name: 'Case details' })).toHaveCount(
    0,
  );
});

test('audit-only and copyright-only staff remain isolated', async ({
  page,
  browser,
}) => {
  await enter(page, 'auditor', '/staff/audit');
  const log = page.getByRole('link', { name: /^.*\.[a-z]+ [a-f0-9-]{36}$/ });
  await expect(log).toHaveCount(12);
  await page.getByRole('button', { name: 'Load more events' }).click();
  await expect.poll(() => log.count()).toBeGreaterThan(12);
  await log.first().click();
  await expect(
    page.getByRole('heading', { name: 'Audit event' }),
  ).toBeVisible();
  await expect(page.getByRole('button', { name: /Edit|Delete/ })).toHaveCount(
    0,
  );
  const id = page.url().split('/').at(-1);
  const immutable = await page.evaluate(async (id) => {
    const { session } = await import('/src/authentication/session.js');
    const response = await fetch(`/api/v1/staff/audit/${id}/`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${session.read().access}` },
    });
    return response.status;
  }, id);
  expect(immutable).toBe(405);
  expect(
    (
      await request(page, 'staff_cases_transition_create', {
        parameters: { id: fixtures.case },
        payload: { revision: 1, note: 'Denied' },
      })
    ).status,
  ).toBe(403);
  await visit(page, '/staff/cases');
  await expect(
    page.getByRole('heading', { name: 'Permission denied' }),
  ).toBeVisible();
  const reviewer = await browser.newPage();
  await enter(
    reviewer,
    'limited',
    `/staff/copyright/${fixtures.isolated_complaint}`,
  );
  await expect(
    reviewer.getByText('claimant@fixtures.example.test'),
  ).toBeVisible();
  expect((await request(reviewer, 'staff_cases_list')).status).toBe(403);
  expect(
    (
      await request(reviewer, 'staff_cases_enforce_create', {
        parameters: { id: fixtures.account_case },
        payload: {
          revision: 0,
          scope: 'account',
          kind: 'suspend',
          confirm: true,
          reason: 'Denied',
        },
      })
    ).status,
  ).toBe(403);
  expect((await request(reviewer, 'staff_audit_list')).status).toBe(403);
  await reviewer.close();
});

test('copyright-linked appeals require copyright review permission for decisions', async ({
  page,
}) => {
  const id = fixtures.appeals.copyright;
  await enter(page, 'appeals_only', `/staff/appeals/${id}`);
  await expect(
    page.getByRole('heading', { name: 'Appeal details' }),
  ).toBeVisible();
  await expect(
    page.getByText(/permissions are required for decisions/),
  ).toBeVisible();
  await expect(
    page.getByRole('button', { name: 'Record appeal decision' }),
  ).toHaveCount(0);
  const options = { parameters: { id } };
  const detail = await request(page, 'staff_appeals_retrieve', options);
  expect(detail.data.case.category).toBe('copyright');
  expect(detail.data).not.toHaveProperty('contact_email');
  const response = await request(page, 'staff_appeals_decide_create', {
    ...options,
    payload: {
      revision: detail.data.case.revision,
      state: 'reversed',
      note: 'Denied',
    },
  });
  expect(response.status).toBe(403);
});
