import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import {
  decision,
  dialog,
  enter,
  fixtures,
  login,
  review,
  verify,
  visit,
} from './fixtures';

const sizes = [375, 768, 1440];
const themes = ['dark', 'light'];

for (const [index, width] of sizes.entries()) {
  for (const [appearance, theme] of themes.entries()) {
    test(`staff console at ${width}px in ${theme} appearance`, async ({
      page,
      browser,
    }) => {
      const number = index * themes.length + appearance;
      const account = `visual_${number}`;
      await page.setViewportSize({ width, height: 950 });
      await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
      const capture = async (state, from = page) => {
        const fullPage = [
          'case-detail',
          'copyright-detail',
          'case-empty',
          'case-200-percent',
        ].includes(state);
        if (fullPage) await from.evaluate(() => window.scrollTo(0, 0));
        await expect
          .poll(() => from.evaluate(() => document.documentElement.scrollWidth))
          .toBeLessThanOrEqual(width);
        await from.screenshot({
          path: `docs/screenshots/m11/${width}-${theme}-${state}.png`,
          animations: 'disabled',
          fullPage,
        });
      };
      const navigate = async (path, heading, state) => {
        await visit(page, path);
        await expect(
          page.getByRole('heading', { name: heading, exact: true }),
        ).toBeVisible();
        if (state) await capture(state);
      };
      await login(page, account);
      await expect(
        page.getByRole('heading', { name: 'Staff access' }),
      ).toBeVisible();
      await expect(page.getByLabel('Password', { exact: true })).toHaveValue(
        '',
      );
      await capture('mfa');
      await verify(page, account);
      await expect(
        page.getByRole('heading', { name: 'Moderation overview' }),
      ).toBeVisible();
      await capture('overview');
      await navigate('/staff/cases', 'Cases');
      await expect(
        page.getByRole('link', { name: `Case ${fixtures.case}` }),
      ).toBeVisible();
      await capture('case-queue');
      await navigate(`/staff/cases/${fixtures.case}`, 'Case details');
      await expect(
        page.getByRole('heading', { name: 'Related reports' }),
      ).toBeVisible();
      await capture('case-detail');
      await page.getByRole('link', { name: 'View case history' }).click();
      await expect(page.getByText('Initial triage completed')).toBeVisible();
      await capture('case-history');
      await page.getByRole('link', { name: /^Back to case / }).click();
      const form = await dialog(page, 'Update case');
      await form.getByLabel('State change').selectOption('investigating');
      await form.getByLabel('Assignment').selectOption('assign');
      await form
        .getByLabel('Moderator account UUID')
        .fill(fixtures.members.issuer);
      await capture('assignment-transition');
      await form.getByRole('button', { name: 'Close Update case' }).click();
      const enforcement = await dialog(page, 'Apply enforcement');
      await enforcement.getByLabel('Enforcement action').selectOption('hide');
      await enforcement
        .getByLabel('Reason', { exact: true })
        .fill('Synthetic moderation review');
      await review(enforcement);
      await capture('enforcement-confirmation');
      await enforcement
        .getByRole('button', { name: 'Close Apply enforcement' })
        .click();
      await navigate(`/staff/cases/${fixtures.visual_case}`, 'Case details');
      const restoration = await dialog(page, 'Restore hide content');
      await restoration
        .getByLabel('Reason', { exact: true })
        .fill('Reassessed the selected action');
      await review(restoration);
      await capture('restoration-confirmation');
      await restoration
        .getByRole('button', { name: 'Close Restore enforcement' })
        .click();
      await navigate(`/staff/cases/${fixtures.empty_case}`, 'Case details');
      await expect(
        page.getByText('No reports are linked to this case.'),
      ).toBeVisible();
      await capture('case-empty');
      await navigate('/staff/copyright', 'Copyright');
      await expect(
        page.getByRole('link', {
          name: `Complaint ${fixtures.visual_complaint}`,
        }),
      ).toBeVisible();
      await capture('copyright-queue');
      await navigate(
        `/staff/copyright/${fixtures.visual_complaint}`,
        'Copyright complaint',
      );
      await expect(
        page.getByRole('heading', { name: 'Claimant and work' }),
      ).toBeVisible();
      await capture('copyright-detail');
      const copyright = await decision(page, 'copyright', 'review');
      await review(copyright);
      await capture('copyright-decision');
      await copyright
        .getByRole('button', { name: 'Close Copyright decision' })
        .click();
      await navigate('/staff/appeals', 'Appeals');
      await expect(
        page.getByRole('link', { name: `Appeal ${fixtures.appeals.visual}` }),
      ).toBeVisible();
      await capture('appeals-queue');
      await navigate(
        `/staff/appeals/${fixtures.appeals.visual}`,
        'Appeal details',
      );
      const appeal = await decision(page, 'appeal', 'referred');
      await review(appeal);
      await capture('appeal-decision');
      await appeal
        .getByRole('button', { name: 'Close Appeal decision' })
        .click();

      await navigate(`/staff/cases/${fixtures.visual_case}`, 'Case details');
      await expect(
        page.getByRole('heading', { name: 'Enforcement history' }),
      ).toBeVisible();
      expect(
        (
          await new AxeBuilder({ page })
            .include('.staff-page')
            .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
            .analyze()
        ).violations,
      ).toEqual([]);
      await page.evaluate(
        () => (document.documentElement.style.fontSize = '200%'),
      );
      await capture('case-200-percent');

      const auditor = await browser.newPage({
        viewport: { width, height: 950 },
        colorScheme: theme,
        reducedMotion: 'reduce',
      });
      await enter(auditor, `visual_audit_${number}`, '/staff/audit');
      await expect(
        auditor.getByRole('heading', { name: 'Audit history' }),
      ).toBeVisible();
      await expect(
        auditor.getByRole('button', { name: 'Load more events' }),
      ).toBeVisible();
      await capture('audit-history', auditor);
      await visit(auditor, '/staff/cases');
      await expect(
        auditor.getByRole('heading', { name: 'Permission denied' }),
      ).toBeVisible();
      await capture('permission-denied', auditor);
      await auditor.close();
    });
  }
}
