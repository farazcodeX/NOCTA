import { expect, test } from '@playwright/test';
import {
  commit,
  decision,
  dialog,
  enter,
  fixtures,
  login,
  record,
  request,
  review,
  visit,
} from './fixtures';

async function mutate(page, operation, id, payload) {
  return request(page, operation, { parameters: { id }, payload });
}
const caseRecord = (page, id) =>
  request(page, ...record('staff_cases_retrieve', id));
const appealRecord = (page, id) =>
  request(page, ...record('staff_appeals_retrieve', id));
const copyrightRecord = (page, id) =>
  request(page, ...record('staff_copyright_retrieve', id));

test('paginated cases, safe reports, revisions, assignments, evidence and linking', async ({
  page,
}) => {
  await enter(page, 'case', '/staff/cases');
  const cases = page.getByRole('link', { name: /^Case [a-f0-9-]{36}$/ });
  await expect(cases).toHaveCount(12);
  await page.getByRole('button', { name: 'Load more cases' }).click();
  await expect.poll(() => cases.count()).toBeGreaterThan(12);
  await page.getByRole('link', { name: `Case ${fixtures.case}` }).click();
  await expect(
    page.getByRole('heading', { name: 'Case details' }),
  ).toBeVisible();
  await page.getByText(/Report .*Spam/).click();
  await expect(page.getByText('Repeated promotional text')).toBeVisible();
  expect(
    (await caseRecord(page, fixtures.case)).data.reports[0],
  ).not.toHaveProperty('reporter');
  const initial = (await caseRecord(page, fixtures.case)).data.revision;
  expect(
    (
      await mutate(page, 'staff_cases_transition_create', fixtures.case, {
        revision: initial,
        state: 'resolved',
        note: 'Invalid transition',
      })
    ).status,
  ).toBe(400);

  const external = [];
  page.on('request', (query) => {
    if (query.url().startsWith('https://evidence.example.test'))
      external.push(query.url());
  });
  const box = await dialog(page, 'Update case');
  await box.getByLabel('State change').selectOption('investigating');
  await box.getByLabel('Assignment').selectOption('assign');
  await box.getByLabel('Moderator account UUID').fill(fixtures.members.issuer);
  await box
    .getByLabel('Note', { exact: true })
    .fill('Verification of evidence reference');
  await box.getByLabel(/Evidence references/).fill('javascript:unsafe');
  await box.getByRole('button', { name: 'Review action' }).click();
  await expect(box.getByRole('alert')).toContainText('HTTP or HTTPS');
  await box
    .getByLabel(/Evidence references/)
    .fill('https://evidence.example.test/reference');
  await review(box);
  expect(
    (
      await mutate(page, 'staff_cases_transition_create', fixtures.case, {
        revision: initial,
        note: 'Concurrent revision from an authorized session',
      })
    ).data.revision,
  ).toBe(initial + 1);
  await box.getByRole('button', { name: 'Confirm action' }).click();
  await expect(page.getByRole('alert')).toContainText('record changed');
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(
    page.getByText(String(initial + 1), { exact: true }),
  ).toBeVisible();

  const retry = await dialog(page, 'Update case');
  await retry.getByLabel('State change').selectOption('investigating');
  await retry.getByLabel('Assignment').selectOption('assign');
  await retry
    .getByLabel('Moderator account UUID')
    .fill(fixtures.members.issuer);
  await retry
    .getByLabel('Note', { exact: true })
    .fill('Verification of evidence reference');
  await retry
    .getByLabel(/Evidence references/)
    .fill('https://evidence.example.test/reference');
  await review(retry);
  await commit(page, retry);
  expect((await caseRecord(page, fixtures.case)).data).toMatchObject({
    assignee: fixtures.members.issuer,
    state: 'investigating',
    revision: initial + 2,
  });
  await page.getByRole('link', { name: 'View case history' }).click();
  await expect(
    page.getByRole('heading', { name: 'Case history' }),
  ).toBeVisible();
  await expect(
    page.getByText('Verification of evidence reference'),
  ).toBeVisible();
  await expect(
    page.getByText('https://evidence.example.test/reference'),
  ).toBeVisible();
  await expect(page.getByText(fixtures.members.listener)).toHaveCount(0);
  expect(external).toEqual([]);

  await visit(page, `/staff/cases/${fixtures.link_case}`);
  const link = await dialog(page, 'Link report');
  await link.getByLabel('Report UUID').fill(fixtures.report);
  await link
    .getByLabel('Reason', { exact: true })
    .fill('Consolidate review into related case');
  await review(link);
  await commit(page, link);
  const linked = (await caseRecord(page, fixtures.link_case)).data;
  expect(linked.reports.map(({ id }) => id)).toContain(fixtures.report);
});

test('confirmed enforcement and precise restoration have live effects', async ({
  page,
  browser,
}) => {
  await enter(page, 'enforcement', `/staff/cases/${fixtures.enforcement_case}`);
  const guest = await browser.newPage();
  await guest.goto('/');
  const published = () =>
    request(guest, ...record('tracks_retrieve', fixtures.enforcement_track));
  expect((await published()).data.id).toBe(fixtures.enforcement_track);
  const base = {
    revision: 0,
    scope: 'content',
    kind: 'hide',
    reason: 'Synthetic review',
    confirm: true,
  };
  for (const correction of [
    { confirm: false },
    { kind: 'suspend' },
    { expires_at: '2000-01-01T00:00:00Z' },
  ]) {
    expect(
      (
        await mutate(
          page,
          'staff_cases_enforce_create',
          fixtures.enforcement_case,
          { ...base, ...correction },
        )
      ).status,
    ).toBe(400);
  }
  const content = await dialog(page, 'Apply enforcement');
  await content.getByLabel('Enforcement action').selectOption('hide');
  await content
    .getByLabel('Reason', { exact: true })
    .fill('Confirmed content review');
  await review(content);
  expect((await published()).data.id).toBe(fixtures.enforcement_track);
  await commit(page, content);
  expect((await published()).status).toBe(404);
  const action = (await caseRecord(page, fixtures.enforcement_case)).data
    .content_actions[0];
  await expect(page.getByText(action.id, { exact: true })).toBeVisible();
  const restore = await dialog(page, 'Restore hide content');
  await restore
    .getByLabel('Reason', { exact: true })
    .fill('Restore the selected action');
  await review(restore);
  await expect(restore.getByText(action.id, { exact: true })).toBeVisible();
  await commit(page, restore);
  expect((await published()).data.id).toBe(fixtures.enforcement_track);
  await guest.close();

  const owner = await browser.newPage();
  await login(owner, 'owner', '/account');
  expect((await request(owner, 'me_retrieve')).data.username).toBe('m11_owner');
  await visit(page, `/staff/cases/${fixtures.account_case}`);
  const account = await dialog(page, 'Apply enforcement');
  await account.getByLabel('Enforcement action').selectOption('suspend');
  await account
    .getByLabel('Reason', { exact: true })
    .fill('Confirmed account review');
  await review(account);
  await expect(
    account.getByText(/Existing sessions are revoked/),
  ).toBeVisible();
  await commit(page, account);
  expect((await request(owner, 'me_retrieve')).status).toBe(403);
  const revive = await dialog(page, 'Restore account suspension');
  await revive
    .getByLabel('Reason', { exact: true })
    .fill('End the selected suspension');
  await review(revive);
  await commit(page, revive);
  expect((await request(owner, 'me_retrieve')).status).toBe(401);
  await login(owner, 'owner', '/account');
  const current = (await request(owner, 'me_restrictions_list')).data.results;
  expect(
    current.some(({ kind, ended_at }) => kind === 'upload' && !ended_at),
  ).toBe(true);
  expect(
    current.some(({ kind, ended_at }) => kind === 'suspend' && ended_at),
  ).toBe(true);
  await owner.close();
});

test('copyright decisions, conflicts and separate confirmed enforcement', async ({
  page,
  browser,
}) => {
  const id = fixtures.primary_complaint;
  await enter(page, 'copyright', '/staff/copyright');
  await page.getByLabel('Order by').selectOption('-created_at');
  await page.getByRole('link', { name: `Complaint ${id}` }).click();
  await expect(page.getByText('claimant@fixtures.example.test')).toBeVisible();
  const current = (await copyrightRecord(page, id)).data;
  expect(current.revision).toBe(0);
  expect(
    (
      await mutate(page, 'staff_copyright_decide_create', id, {
        revision: current.revision,
        state: 'accepted',
        note: 'Invalid direct acceptance',
      })
    ).status,
  ).toBe(400);
  const pending = await decision(page, 'copyright', 'rejected');
  await review(pending);
  expect(
    (
      await mutate(page, 'staff_copyright_decide_create', id, {
        revision: current.revision,
        state: 'review',
        note: 'Concurrent review',
      })
    ).data.state,
  ).toBe('review');
  await pending.getByRole('button', { name: 'Confirm action' }).click();
  await expect(page.getByRole('alert')).toContainText('record changed');
  await expect(page.getByText('Review', { exact: true })).toBeVisible();
  const guest = await browser.newPage();
  await guest.goto('/');
  await reviewAndCommit(page, await decision(page, 'copyright', 'accepted'));
  const accepted = (await copyrightRecord(page, id)).data;
  expect(accepted.state).toBe('accepted');
  expect(
    await request(guest, ...record('tracks_retrieve', current.track)),
  ).toMatchObject({
    data: { id: current.track },
  });
  await page.getByRole('link', { name: current.case, exact: true }).click();
  const action = await dialog(page, 'Apply enforcement');
  await action.getByLabel('Enforcement action').selectOption('quarantine');
  await action
    .getByLabel('Reason', { exact: true })
    .fill('Authorized separate enforcement');
  await reviewAndCommit(page, action);
  expect((await copyrightRecord(page, id)).data.state).toBe('restricted');
  expect(
    (await request(guest, ...record('tracks_retrieve', current.track))).status,
  ).toBe(404);
  await guest.close();
  await visit(page, `/staff/copyright/${id}`);
  await reviewAndCommit(page, await decision(page, 'copyright', 'resolved'));
  await expect(page.getByText('Resolved', { exact: true })).toBeVisible();
  await visit(page, `/staff/copyright/${fixtures.rejected_complaint}`);
  await reviewAndCommit(page, await decision(page, 'copyright', 'rejected'));
  await expect(page.getByText('Rejected', { exact: true })).toBeVisible();
});

test('appeal decisions are independent, revision aware and final where applicable', async ({
  page,
  browser,
}) => {
  await enter(page, 'appeals', '/staff/appeals');
  await expect(
    page.getByRole('link', { name: `Appeal ${fixtures.appeals.upheld}` }),
  ).toBeVisible();
  const ownActor = await browser.newPage();
  await enter(ownActor, 'issuer', `/staff/appeals/${fixtures.appeals.upheld}`);
  const own = (await appealRecord(ownActor, fixtures.appeals.upheld)).data;
  const denied = await decision(ownActor, 'appeal', 'upheld');
  await review(denied);
  await denied.getByRole('button', { name: 'Confirm action' }).click();
  await expect(denied.getByRole('alert')).toContainText('do not have access');
  expect((await appealRecord(ownActor, own.id)).data.state).toBe('pending');
  await ownActor.close();

  for (const [key, outcome] of [
    ['upheld', 'upheld'],
    ['reversed', 'referred'],
    ['reversed', 'reversed'],
    ['modified', 'modified'],
  ]) {
    const id = fixtures.appeals[key];
    await visit(page, `/staff/appeals/${id}`);
    const before = (await appealRecord(page, id)).data;
    await expect(
      page.getByText('Please reconsider this recorded action.'),
    ).toBeVisible();
    const form = await decision(page, 'appeal', outcome);
    if (outcome === 'modified') {
      expect(
        (
          await mutate(page, 'staff_appeals_decide_create', id, {
            revision: before.case.revision,
            state: 'modified',
            note: 'Invalid',
            expires_at: '2099-01-01T00:00:00Z',
          })
        ).status,
      ).toBe(400);
      const earlier = await page.evaluate(() => {
        const date = new Date(Date.now() + 86_400_000);
        const local = new Date(
          date.getTime() - date.getTimezoneOffset() * 60_000,
        );
        return local.toISOString().slice(0, 16);
      });
      await form.getByLabel('New expiry (local time)').fill(earlier);
    }
    await reviewAndCommit(page, form);
    const after = (await appealRecord(page, id)).data;
    expect(after.state).toBe(outcome);
    if (outcome === 'reversed') expect(after.action.ended_at).toBeTruthy();
    if (outcome === 'modified')
      expect(Date.parse(after.action.expires_at)).toBeLessThan(
        Date.parse(before.action.expires_at),
      );
    if (outcome !== 'referred') {
      await expect(
        page.getByText('The recorded outcome is final.'),
      ).toBeVisible();
      expect(
        (
          await mutate(page, 'staff_appeals_decide_create', id, {
            revision: after.case.revision,
            state: 'reversed',
            note: 'Final state cannot change',
          })
        ).status,
      ).toBe(400);
    }
  }
});

async function reviewAndCommit(page, box) {
  await review(box);
  await commit(page, box);
}
