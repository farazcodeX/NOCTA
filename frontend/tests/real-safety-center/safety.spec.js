import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

const track = '44444444-4444-4444-8444-000000000001';
const password = 'Night-music-4829!long';

async function login(page, username, path = '/safety') {
  await page.goto(`/auth/sign-in?returnTo=${encodeURIComponent(path)}`);
  await credentials(page, username, 'Sign in');
  await expect(page).toHaveURL((url) => url.pathname === path);
}
async function credentials(page, username, submit, secret = password) {
  await page.getByLabel('Username', { exact: true }).fill(username);
  await page.getByLabel('Password', { exact: true }).fill(secret);
  await page.getByRole('button', { name: submit, exact: true }).click();
}
async function visit(page, path) {
  await page.evaluate((target) => {
    history.pushState({}, '', target);
    dispatchEvent(new PopStateEvent('popstate'));
  }, path);
  await expect(page).toHaveURL((url) => url.pathname === path);
}
async function request(page, operation, options) {
  return page.evaluate(
    async ({ operation, options }) => {
      const { authClient } = await import('/src/authentication/client.js');
      try {
        return { data: await authClient().request(operation, options) };
      } catch (error) {
        return { status: error.status };
      }
    },
    { operation, options },
  );
}
async function reportDialog(page, type, name) {
  await page
    .getByRole('button', { name: `More options for ${name}`, exact: true })
    .first()
    .click();
  await page
    .getByRole('menuitem', { name: `Report ${type}`, exact: true })
    .click();
  return page.getByRole('dialog', { name: `Report ${type}` });
}
async function submit(
  dialog,
  reason = 'spam',
  details = 'Repeated promotional messages',
) {
  await dialog
    .getByRole('combobox', { name: 'Reason', exact: true })
    .selectOption(reason);
  await dialog
    .getByRole('textbox', { name: 'Details', exact: true })
    .fill(details);
  await dialog.getByRole('button', { name: 'Submit report' }).click();
  await expect(dialog.getByRole('status')).toContainText('Report received');
}
async function appeal(page, section) {
  await page
    .getByRole('region', { name: section, exact: true })
    .getByRole('button', { name: /Request review/ })
    .click();
  return page.getByRole('dialog', { name: 'Request review' });
}
async function submitAppeal(dialog) {
  await dialog
    .getByLabel('Appeal reason')
    .fill('Please review the circumstances of this action.');
  await dialog.getByRole('button', { name: 'Submit appeal' }).click();
  await expect(dialog).toHaveCount(0);
}

test('real contextual reports, duplicates, ownership and withdrawal', async ({
  page,
  browser,
}) => {
  await login(page, 'm3_listener', `/track/${track}`);
  const dialog = await reportDialog(page, 'track', 'Midnight Run');
  await dialog.getByRole('button', { name: 'Submit report' }).click();
  await expect(dialog.getByRole('alert')).toContainText('Choose a reason');
  await expect(dialog.getByLabel('Reason').locator('option')).toHaveCount(11);
  await submit(dialog);
  await dialog.getByRole('link', { name: 'View submitted report' }).click();
  await expect(
    page.getByRole('heading', { name: 'Report details' }),
  ).toBeVisible();
  await expect(page.getByText('Repeated promotional messages')).toBeVisible();
  const id = page.url().split('/').at(-1);
  const payload = {
    track,
    reason: 'spam',
    details: 'Repeated promotional messages',
  };
  const duplicate = await request(page, 'reports_create', { payload });
  expect(duplicate.data.id).toBe(id);
  expect(duplicate.data).not.toHaveProperty('case');
  expect(duplicate.data).not.toHaveProperty('reporter');
  expect(
    (
      await request(page, 'reports_create', {
        payload: { ...payload, details: 'Changed' },
      })
    ).status,
  ).toBe(409);
  expect(
    (
      await request(page, 'reports_create', {
        payload: { ...payload, track: crypto.randomUUID() },
      })
    ).status,
  ).toBe(400);
  expect(
    (
      await request(page, 'reports_create', {
        payload: { ...payload, playlist: crypto.randomUUID() },
      })
    ).status,
  ).toBe(400);
  const other = await browser.newPage();
  await login(other, 'm3_composer', `/safety/reports/${id}`);
  await expect(
    other.getByRole('heading', { name: 'Record unavailable' }),
  ).toBeVisible();
  await other.close();
  await page
    .getByRole('button', { name: 'Withdraw report', exact: true })
    .click();
  await page.getByRole('button', { name: 'Confirm withdrawal' }).click();
  await expect(page.getByRole('status')).toHaveText('Report withdrawn.');
  await expect(
    page.getByRole('button', { name: 'Withdraw report', exact: true }),
  ).toHaveCount(0);
  const previous = (await request(page, 'reports_list')).data.results.find(
    (row) => row.reason === 'fraud',
  );
  await visit(page, `/safety/reports/${previous.id}`);
  await page
    .getByRole('button', { name: 'Withdraw report', exact: true })
    .click();
  await page.getByRole('button', { name: 'Confirm withdrawal' }).click();
  await expect(page.getByRole('dialog').getByRole('alert')).toContainText(
    'no longer eligible',
  );
  await page.getByRole('button', { name: 'Keep report' }).click();
  await expect(
    page.getByRole('button', { name: 'Withdraw report', exact: true }),
  ).toHaveCount(0);

  await visit(page, `/track/${track}`);
  const comment = await reportDialog(
    page,
    'comment',
    'Comment by @m3_composer',
  );
  await submit(comment, 'harassment');
  await comment.getByRole('button', { name: 'Done', exact: true }).click();
  await visit(page, '/profiles/m3_composer');
  const profile = await reportDialog(page, 'account', '@m3_composer');
  await submit(profile, 'impersonation');
  await profile.getByRole('button', { name: 'Done', exact: true }).click();
  const list = await page.request.get(
    '/api/v1/playlists/?search=M3%20Aurora%20Collection',
  );
  const playlist = (await list.json()).results.find(
    (row) => row.title === 'M3 Aurora Collection',
  );
  await visit(page, `/playlists/${playlist.id}`);
  await submit(await reportDialog(page, 'playlist', playlist.title), 'other');
});

test('report keyboard flow survives a real interrupted submission', async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 960 });
  await login(page, 'm3_listener', `/track/${track}`);
  const options = page.getByRole('button', {
    name: 'More options for Midnight Run',
    exact: true,
  });
  await page.evaluate(() => {
    document.documentElement.style.fontSize = '200%';
  });
  await options.focus();
  await page.keyboard.press('ArrowDown');
  await expect(
    page.getByRole('menuitem', { name: 'Report track' }),
  ).toBeFocused();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
  await page.keyboard.press('Enter');
  const dialog = page.getByRole('dialog', { name: 'Report track' });
  await expect(dialog).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(options).toBeFocused();
  await page.evaluate(() => {
    document.documentElement.style.fontSize = '';
  });
  await reportDialog(page, 'track', 'Midnight Run');
  await dialog.getByRole('combobox', { name: 'Reason' }).selectOption('unsafe');
  const details = dialog.getByRole('textbox', { name: 'Details', exact: true });
  await details.fill('A transport recovery fixture.');
  const button = dialog.getByRole('button', { name: 'Submit report' });
  let release;
  const blocked = new Promise((resolve) => {
    release = resolve;
  });
  await page.route('**/api/v1/reports/', async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    await blocked;
    return route.abort('connectionfailed');
  });
  try {
    await button.click();
    await expect(
      dialog.getByRole('button', { name: 'Submitting…' }),
    ).toBeDisabled();
    release();
    await expect(dialog.getByRole('alert')).toContainText(
      'could not be confirmed',
    );
  } finally {
    release();
    await page.unrouteAll({ behavior: 'wait' });
  }
  await expect(details).toHaveValue('A transport recovery fixture.');
  await button.click();
  await expect(dialog.getByRole('status')).toContainText('Report received');
  const rows = (await request(page, 'reports_list')).data.results;
  expect(
    rows.filter((row) => row.track === track && row.reason === 'unsafe'),
  ).toHaveLength(1);
});

test('reports paginate and leave private state on sign-out', async ({
  page,
}) => {
  await login(page, 'safety_paging', '/safety/reports');
  const links = page.getByRole('link', { name: /^Report [0-9a-f]{8}$/ });
  await expect(links).toHaveCount(12);
  await page.getByRole('button', { name: 'Load more reports' }).click();
  await expect(links).toHaveCount(13);
  await visit(page, '/account');
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page).toHaveURL(/\/auth\/sign-in/);
  await login(page, 'safety_visual_6', '/safety/reports');
  await expect(
    page.getByRole('heading', { name: 'No reports yet' }),
  ).toBeVisible();
  await expect(links).toHaveCount(0);
});

test('real owned appeals, eligibility and restricted review credential boundaries', async ({
  page,
  browser,
}) => {
  await login(page, 'safety_visual_6', '/safety/restrictions');
  const account = (await request(page, 'me_restrictions_list')).data.results[0];
  const content = (await request(page, 'me_content_restrictions_list')).data
    .results[0];
  expect(account).not.toHaveProperty('reason');
  expect(content).not.toHaveProperty('case');
  const form = await appeal(page, 'Account restrictions');
  await form.getByRole('button', { name: 'Submit appeal' }).click();
  await expect(form.getByRole('alert')).toContainText('Enter an appeal reason');
  await submitAppeal(form);
  await page.getByRole('link', { name: 'View appeal', exact: true }).click();
  await expect(page.getByText('Pending', { exact: true })).toBeVisible();
  expect(
    (
      await request(page, 'appeals_create', {
        payload: { account_action: account.id, reason: 'Duplicate' },
      })
    ).status,
  ).toBe(409);
  expect(
    (
      await request(page, 'appeals_create', {
        payload: {
          account_action: account.id,
          content_action: content.id,
          reason: 'Two actions',
        },
      })
    ).status,
  ).toBe(400);
  expect(
    (await request(page, 'me_restrictions_list')).data.results[0].ended_at,
  ).toBeNull();
  const other = await browser.newPage();
  await login(other, 'm3_composer', '/safety/restrictions');
  expect(
    (
      await request(other, 'appeals_create', {
        payload: { account_action: account.id, reason: 'Foreign' },
      })
    ).status,
  ).toBe(400);
  const expired = (await request(other, 'me_content_restrictions_list')).data
    .results[0];
  expect(
    (
      await request(other, 'appeals_create', {
        payload: {
          content_action: expired.id,
          reason: 'Outside the policy window',
        },
      })
    ).status,
  ).toBe(400);
  await other.close();

  await page.goto('/auth/sign-in');
  const refused = page.waitForResponse(
    (r) =>
      new URL(r.url()).pathname === '/api/v1/auth/login/' &&
      r.request().method() === 'POST',
  );
  await credentials(page, 'safety_review_6', 'Sign in');
  expect((await refused).ok()).toBe(false);
  await page.getByRole('link', { name: 'Restricted review access' }).click();
  // Both routes have identically labeled credential fields. Wait for the
  // restricted route so the inputs on the departing form cannot match.
  const reviewPage = page.getByRole('main').filter({
    has: page.getByRole('heading', {
      name: 'Restricted review access',
      exact: true,
    }),
  });
  await expect(reviewPage).toBeVisible();
  const [issued] = await Promise.all([
    page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === '/api/v1/review-access/' &&
        response.request().method() === 'POST',
    ),
    credentials(reviewPage, 'safety_review_6', 'Continue to review'),
  ]);
  expect(issued.status()).toBe(200);
  const token = (await issued.json()).access;
  await expect(
    page.getByRole('heading', { name: 'Account suspension' }),
  ).toBeVisible();
  const headers = { Authorization: `Bearer ${token}` };
  for (const path of [
    '/api/v1/me/',
    '/api/v1/tracks/',
    `/api/v1/tracks/${track}/stream/`,
    '/api/v1/reports/',
  ]) {
    const response = await page.request.get(path, { headers });
    expect([401, 403]).toContain(response.status());
  }
  const refresh = await page.request.post('/api/v1/auth/refresh/', {
    data: { refresh: token },
  });
  expect(refresh.ok()).toBe(false);
  expect(
    await page.evaluate(
      (access) =>
        [localStorage, sessionStorage].some((storage) =>
          Object.values(storage).some((value) => value.includes(access)),
        ),
      token,
    ),
  ).toBe(false);
  await submitAppeal(await appeal(page, 'Account restrictions'));
  await page.getByRole('link', { name: 'View appeal', exact: true }).click();
  await expect(page.getByText('Pending', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Exit review access' }).click();
  await expect(page).toHaveURL(/auth\/sign-in/);
  await page.goBack();
  await expect(
    page.getByRole('heading', { name: 'Restricted review access' }),
  ).toBeVisible();
  await expect(page.getByText('Pending', { exact: true })).toHaveCount(0);
});

for (const [index, [width, theme]] of [
  [375, 'dark'],
  [375, 'light'],
  [768, 'dark'],
  [768, 'light'],
  [1440, 'dark'],
  [1440, 'light'],
].entries()) {
  test(`safety evidence at ${width}px in ${theme} mode`, async ({ page }) => {
    await page.setViewportSize({ width, height: 960 });
    await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
    await page.addInitScript(
      (value) => localStorage.setItem('nocta-appearance', value),
      theme,
    );
    const shot = async (name, target) => {
      if (target)
        await target.evaluate((node) =>
          node.scrollIntoView({ block: 'center' }),
        );
      else if (!(await page.getByRole('dialog').count()))
        await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({
        path: `docs/screenshots/m10/${width}-${theme}-${name}.png`,
      });
    };
    await login(page, `safety_visual_${index}`, '/account');
    await page
      .getByRole('link', { name: 'Safety Center', exact: true })
      .click();
    await expect(page.getByText('1 account restriction record.')).toBeVisible();
    await shot('overview');
    await page.getByRole('link', { name: 'My reports', exact: true }).click();
    await expect(
      page.getByRole('heading', { name: 'No reports yet' }),
    ).toBeVisible();
    await shot('reports-empty');
    await visit(page, `/track/${track}`);
    const dialog = await reportDialog(page, 'track', 'Midnight Run');
    await shot('report-dialog');
    await dialog.getByRole('button', { name: 'Submit report' }).click();
    await expect(dialog.getByRole('alert')).toBeVisible();
    await shot('report-validation');
    await submit(dialog);
    await shot('report-received');
    await dialog.getByRole('link', { name: 'View submitted report' }).click();
    await expect(page.getByText('Repeated promotional messages')).toBeVisible();
    await shot('report-detail');
    await page.getByRole('link', { name: 'Back to My reports' }).click();
    await expect(
      page.getByRole('link', { name: /^Report [0-9a-f]{8}$/ }),
    ).toBeVisible();
    await shot('reports-populated');
    await page.getByRole('link', { name: /^Report [0-9a-f]{8}$/ }).click();
    await page
      .getByRole('button', { name: 'Withdraw report', exact: true })
      .click();
    await shot('withdraw-confirmation');
    await page.getByRole('button', { name: 'Confirm withdrawal' }).click();
    await expect(page.getByRole('status')).toHaveText('Report withdrawn.');
    await shot('report-withdrawn');
    await visit(page, '/safety/restrictions');
    await expect(
      page.getByRole('heading', { name: 'Upload restriction' }),
    ).toBeVisible();
    await expect(
      page.getByRole('heading', { name: 'Content hidden' }),
    ).toBeVisible();
    await shot(
      'account-restrictions',
      page.getByRole('heading', { name: 'Account restrictions' }),
    );
    await shot(
      'content-restrictions',
      page.getByRole('heading', { name: 'Content restrictions' }),
    );
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    await page.evaluate(
      () => (document.documentElement.style.fontSize = '200%'),
    );
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
    await shot(
      'restrictions-200-percent',
      page.getByRole('heading', { name: 'Account restrictions' }),
    );
    await page.evaluate(() => (document.documentElement.style.fontSize = ''));
    const form = await appeal(page, 'Content restrictions');
    await shot('appeal-form');
    await submitAppeal(form);
    await shot(
      'appeal-submitted',
      page.getByText('Appeal submitted.', { exact: false }),
    );
    await page.getByRole('link', { name: 'View appeal', exact: true }).click();
    await expect(page.getByText('Pending', { exact: true })).toBeVisible();
    await shot('appeal-detail');
    await page.getByRole('link', { name: 'Back to Appeals' }).click();
    await expect(
      page.getByRole('link', { name: /^Appeal [0-9a-f]{8}$/ }),
    ).toBeVisible();
    await shot('appeals');
    await page.goto('/review-access');
    await expect(
      page.getByRole('heading', { name: 'Restricted review access' }),
    ).toBeVisible();
    await shot('review-access');
    await credentials(
      page,
      `safety_review_${index}`,
      'Continue to review',
      'Incorrect password',
    );
    await expect(page.getByRole('alert')).toContainText(
      'Review access could not be granted',
    );
    await shot('review-error');
    await credentials(page, `safety_review_${index}`, 'Continue to review');
    await expect(
      page.getByRole('heading', { name: 'Account suspension' }),
    ).toBeVisible();
    await shot('review-restrictions');
  });
}
