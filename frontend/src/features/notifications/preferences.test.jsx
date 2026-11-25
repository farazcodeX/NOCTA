import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { beforeEach, expect, it, vi } from 'vitest';
import { createQueryCache } from '../../application/query';
import { session } from '../../authentication/session';
import { NotificationPreferences } from './NotificationPreferences';

const request = vi.hoisted(() => vi.fn());
vi.mock('../../authentication/client', () => ({
  authClient: () => ({ request }),
}));

function setup() {
  render(
    <QueryClientProvider client={createQueryCache()}>
      <NotificationPreferences />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  session.forget();
  session.set({ access: 'first', refresh: 'first' });
  request.mockReset();
});

it('shows confirmed switch states and serializes keyboard saves', async () => {
  let confirm;
  request
    .mockResolvedValueOnce({ social: true, music: false })
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          confirm = resolve;
        }),
    );
  setup();
  expect(
    screen.getByText('Loading notification preferences'),
  ).toBeInTheDocument();
  const social = await screen.findByRole('switch', {
    name: 'Social activity',
    checked: true,
  });
  expect(
    screen.getByRole('switch', { name: 'New music', checked: false }),
  ).toBeVisible();
  social.focus();
  await userEvent.keyboard('[Space][Space]');
  expect(request).toHaveBeenCalledTimes(2);
  expect(request).toHaveBeenLastCalledWith(
    'me_notification_preferences_partial_update',
    { payload: { social: false } },
  );
  expect(social).toHaveAttribute('aria-checked', 'true');
  await act(async () => confirm({ social: false, music: false }));
  expect(await screen.findByText('Preference saved.')).toBeVisible();
  expect(social).toHaveAttribute('aria-checked', 'false');
  expect(social).toHaveFocus();
});

it('retries a failed load and keeps saved values after a failed write', async () => {
  const defaults = { social: true, music: true };
  request
    .mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValueOnce(defaults)
    .mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValueOnce(defaults);
  setup();
  await userEvent.click(
    await screen.findByRole('button', { name: 'Try again' }),
  );
  const music = await screen.findByRole('switch', { name: 'New music' });
  await userEvent.click(music);
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'couldn’t be confirmed',
  );
  expect(music).toHaveAttribute('aria-checked', 'true');
  expect(request).toHaveBeenCalledTimes(4);
});

it('cancels a pending read across account changes and hides settings on logout', async () => {
  let complete;
  request
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          complete = resolve;
        }),
    )
    .mockResolvedValueOnce({ social: false });
  setup();
  const { signal } = request.mock.calls[0][1];
  act(() => {
    session.forget();
    session.set({ access: 'second', refresh: 'second' });
  });
  expect(signal.aborted).toBe(true);
  await act(async () => complete({ social: true, music: true }));
  expect(
    await screen.findByRole('switch', {
      name: 'Social activity',
      checked: false,
    }),
  ).toBeVisible();
  expect(screen.queryByRole('switch', { name: 'New music' })).toBeNull();
  act(() => session.forget());
  expect(screen.queryByRole('switch')).toBeNull();
});
