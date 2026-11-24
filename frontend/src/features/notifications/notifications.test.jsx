import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  act,
  render,
  renderHook,
  screen,
  waitFor,
} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Link, MemoryRouter, useLocation } from 'react-router-dom';
import { QueryClientProvider } from '@tanstack/react-query';
import { createQueryCache } from '../../application/query';
import { session } from '../../authentication/session';
import Notifications from './Notifications';
import { notificationDestination, useUnreadCount } from './data';
const request = vi.hoisted(() => vi.fn());
vi.mock('../../authentication/client', () => ({
  authClient: () => ({ request }),
}));
const item = {
  id: 'row',
  actor_name: 'night artist',
  actor_display_name: 'Night Artist',
  kind: 'like',
  track: 'track',
  target_title: 'Quiet hours',
  read_at: null,
  created_at: '2026-11-17T10:00:00Z',
};
function wrapper({ children }) {
  return (
    <QueryClientProvider client={createQueryCache()}>
      <MemoryRouter initialEntries={['/notifications']}>
        {children}
      </MemoryRouter>
    </QueryClientProvider>
  );
}
beforeEach(() => {
  request.mockReset();
  session.set({ access: 'test', refresh: 'test' });
});
afterEach(() => {
  session.forget();
  vi.useRealTimers();
  Object.defineProperty(document, 'visibilityState', {
    configurable: true,
    value: 'visible',
  });
});
function answer(rows = [item]) {
  request.mockImplementation(async (operation) =>
    operation === 'notifications_unread_count_retrieve'
      ? {
          count: rows.filter((row) => !row.read_at).length,
          as_of: '2026-11-17T10:01:00Z',
        }
      : { count: rows.length, results: rows, next: null },
  );
}
describe('notification center', () => {
  it('uses real destination fields and safely encodes usernames', () => {
    expect(notificationDestination({ actor_name: 'night artist' })).toBe(
      '/profiles/night%20artist',
    );
    expect(notificationDestination({ playlist: 'playlist' })).toBe(
      '/playlists/playlist',
    );
    expect(
      notificationDestination({ track: 'track', comment: 'comment' }),
    ).toBe('/track/track?comment=comment#discussion-heading');
  });
  it('renders actual actor, target and unread text, sends filters to the server', async () => {
    answer();
    render(<Notifications />, { wrapper });
    expect(
      await screen.findByRole('link', { name: 'Quiet hours', exact: true }),
    ).toHaveAttribute('href', '/track/track');
    expect(
      screen.getByText('Unread', { exact: true, selector: 'span' }),
    ).toBeVisible();
    await userEvent.selectOptions(screen.getByLabelText('Category'), 'social');
    await waitFor(() =>
      expect(request).toHaveBeenCalledWith(
        'notifications_list',
        expect.objectContaining({
          query: expect.objectContaining({ category: 'social' }),
        }),
      ),
    );
    await userEvent.selectOptions(screen.getByLabelText('Show'), 'unread');
    await waitFor(() =>
      expect(request).toHaveBeenCalledWith(
        'notifications_list',
        expect.objectContaining({
          query: expect.objectContaining({ status: 'unread' }),
        }),
      ),
    );
  });
  it('shows loading, error and retry without fake rows', async () => {
    request.mockRejectedValue({ status: 503 });
    render(<Notifications />, { wrapper });
    expect(
      screen.getByText('Loading Notifications', { exact: true }),
    ).toBeVisible();
    expect(
      await screen.findByText('Couldn’t load notifications'),
    ).toBeVisible();
    answer([]);
    await userEvent.click(
      screen.getByRole('button', { name: 'Try again', exact: true }),
    );
    expect(await screen.findByText('No notifications yet')).toBeVisible();
  });
  it('locks repeated read requests and never navigates on a failed write', async () => {
    answer();
    render(<Notifications />, { wrapper });
    const button = await screen.findByRole('button', {
      name: 'Mark as read: notification from @night artist',
    });
    let reject;
    request.mockImplementation((operation) =>
      operation === 'notifications_create'
        ? new Promise((resolve, no) => (reject = no))
        : Promise.resolve(
            operation === 'notifications_list'
              ? { results: [item], count: 1, next: null }
              : { count: 1, as_of: '2026-11-17T10:01:00Z' },
          ),
    );
    await act(async () => {
      button.click();
      button.click();
    });
    expect(
      request.mock.calls.filter(
        ([operation]) => operation === 'notifications_create',
      ),
    ).toHaveLength(1);
    await act(async () => reject({ status: 404 }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'no longer available',
    );
  });
  it('does not redirect after the listener leaves while a read is pending', async () => {
    answer();
    function CurrentPage() {
      const location = useLocation();
      return (
        <>
          <p data-testid="location">{location.pathname}</p>
          {location.pathname === '/notifications' && <Notifications />}
          <Link to="/library">Library</Link>
        </>
      );
    }
    render(<CurrentPage />, { wrapper });
    const target = await screen.findByRole('link', { name: 'Quiet hours' });
    const existingAnswer = request.getMockImplementation();
    let complete;
    request.mockImplementation((operation) =>
      operation === 'notifications_create'
        ? new Promise((resolve) => (complete = resolve))
        : existingAnswer(operation),
    );
    await userEvent.click(target);
    expect(complete).toBeTypeOf('function');
    await userEvent.click(screen.getByRole('link', { name: 'Library' }));
    await act(async () => complete({}));
    expect(screen.getByTestId('location')).toHaveTextContent('/library');
  });
  it('uses the server cutoff for mark-all rather than the client clock or current filter', async () => {
    answer();
    render(<Notifications />, { wrapper });
    await screen.findByText('Quiet hours');
    await userEvent.click(
      screen.getByRole('button', { name: 'Mark all as read', exact: true }),
    );
    expect(request).toHaveBeenCalledWith('notifications_read_all_create', {
      payload: { before: '2026-11-17T10:01:00Z' },
    });
  });
  it('does not request notification data anonymously', async () => {
    session.forget();
    renderHook(() => useUnreadCount(true), { wrapper });
    await act(async () => {});
    expect(request).not.toHaveBeenCalled();
  });
  it('polls only in the foreground and stops after logout', async () => {
    vi.useFakeTimers();
    answer([]);
    renderHook(() => useUnreadCount(true), { wrapper });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    const first = request.mock.calls.length;
    expect(first).toBe(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(60001);
    });
    expect(request.mock.calls.length).toBe(2);
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'hidden',
    });
    await act(async () =>
      document.dispatchEvent(new Event('visibilitychange')),
    );
    await act(async () => {
      await vi.advanceTimersByTimeAsync(120000);
    });
    expect(request.mock.calls.length).toBe(2);
    await act(async () => session.forget());
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'visible',
    });
    await act(async () =>
      document.dispatchEvent(new Event('visibilitychange')),
    );
    await act(async () => {
      await vi.advanceTimersByTimeAsync(120000);
    });
    expect(request.mock.calls.length).toBe(2);
  });
});
