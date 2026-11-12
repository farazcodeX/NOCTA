import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect, vi, afterEach } from 'vitest';
import AuthPage, { PasswordField, validateAuth } from './AuthPages';
import { makeAuthClient, safeDestination } from './client';
import { makeSession, session } from './session';
const json = (data, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { 'content-type': 'application/json' },
  });
afterEach(() => session.forget());
describe('authentication contract and session races', () => {
  it('serializes rotation across concurrent 401 responses and retries with the new pair', async () => {
    const credentials = makeSession();
    credentials.set({ access: 'old', refresh: 'old-refresh' });
    let rotations = 0;
    const send = vi.fn(async (url, options) => {
      if (url.pathname.endsWith('/refresh/')) {
        rotations++;
        expect(JSON.parse(options.body)).toEqual({ refresh: 'old-refresh' });
        return json({ access: 'new', refresh: 'new-refresh' });
      }
      return options.headers.get('Authorization') === 'Bearer old'
        ? json({}, 401)
        : json({ username: 'listener' });
    });
    const client = makeAuthClient({
      origin: 'https://api.test',
      credentials,
      send,
    });
    const results = await Promise.all([
      client.request('me_retrieve'),
      client.request('me_retrieve'),
    ]);
    expect(rotations).toBe(1);
    expect(results[0].username).toBe('listener');
    expect(credentials.read().refresh).toBe('new-refresh');
  });
  it('never restores credentials when logout wins a pending refresh', async () => {
    const credentials = makeSession();
    credentials.set({ access: 'old', refresh: 'refresh' });
    let release;
    const send = vi.fn(async (url) =>
      url.pathname.endsWith('/refresh/')
        ? new Promise((resolve) => {
            release = resolve;
          })
        : json({}, 401),
    );
    const client = makeAuthClient({
      origin: 'https://api.test',
      credentials,
      send,
    });
    const pending = client.request('me_retrieve');
    await waitFor(() => expect(release).toBeDefined());
    credentials.forget();
    release(json({ access: 'new', refresh: 'new' }));
    await expect(pending).rejects.toThrow();
    expect(credentials.read()).toBeNull();
  });
  it('does not complete a pending anonymous login after a local logout', async () => {
    const credentials = makeSession();
    let release;
    const client = makeAuthClient({
      origin: 'https://api.test',
      credentials,
      send: () =>
        new Promise((resolve) => {
          release = resolve;
        }),
    });
    const pending = client.login({ username: 'listener', password: 'fixture' });
    credentials.forget();
    release(json({ access: 'new', refresh: 'new' }));
    await expect(pending).rejects.toThrow('Session changed');
    expect(credentials.read()).toBeNull();
  });
  it('clears a rejected refresh without looping', async () => {
    const credentials = makeSession();
    credentials.set({ access: 'old', refresh: 'bad' });
    const send = vi.fn(async () => json({}, 401));
    const client = makeAuthClient({
      origin: 'https://api.test',
      credentials,
      send,
    });
    await expect(client.request('me_retrieve')).rejects.toMatchObject({
      status: 401,
    });
    expect(send).toHaveBeenCalledTimes(2);
    expect(credentials.read()).toBeNull();
  });
  it('clears local credentials even when logout cannot reach the server', async () => {
    const credentials = makeSession();
    credentials.set({ access: 'old', refresh: 'old' });
    const client = makeAuthClient({
      origin: 'https://api.test',
      credentials,
      send: async () => {
        throw new Error('offline');
      },
    });
    await expect(client.logout()).rejects.toThrow('offline');
    expect(credentials.read()).toBeNull();
  });
  it.each([
    'https://evil.test',
    '//evil.test',
    '/\\evil.test',
    '/auth/sign-in',
    ' /account',
  ])('rejects unsafe return destination %s', (value) =>
    expect(safeDestination(value)).toBe('/account'),
  );
  it('preserves internal destinations', () =>
    expect(safeDestination('/account?view=profile')).toBe(
      '/account?view=profile',
    ));
});
describe('forms', () => {
  it('validates registration and sign in without inventing a login password policy', () => {
    expect(
      validateAuth('register', {
        username: 'x',
        email: 'bad',
        password: 'short',
        password_confirm: 'other',
      }),
    ).toHaveProperty('password_confirm');
    expect(
      validateAuth('sign-in', { username: 'x', password: 'short' }),
    ).toEqual({});
    expect(validateAuth('sign-in', {})).toHaveProperty('username');
    expect(validateAuth('verify', { token: 'bad' })).toHaveProperty('token');
  });
  it('keeps passwords masked until explicitly revealed', () => {
    render(
      <PasswordField label="Password" type="text" defaultValue="private" />,
    );
    expect(screen.getByLabelText('Password')).toHaveAttribute(
      'type',
      'password',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Show password' }));
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text');
  });
  it('announces validation and links errors to fields', () => {
    render(
      <MemoryRouter>
        <AuthPage mode="register" />
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }));
    expect(screen.getByRole('alert')).toHaveTextContent('highlighted fields');
    expect(screen.getByLabelText('Username')).toHaveAttribute(
      'aria-invalid',
      'true',
    );
  });
  it('shows generic recovery feedback and prevents duplicate requests while pending', async () => {
    let release;
    const send = vi.spyOn(globalThis, 'fetch').mockImplementation(
      () =>
        new Promise((resolve) => {
          release = resolve;
        }),
    );
    render(
      <MemoryRouter>
        <AuthPage mode="forgot-password" />
      </MemoryRouter>,
    );
    fireEvent.change(screen.getByLabelText('Email'), {
      target: { value: 'listener@example.test' },
    });
    fireEvent.click(
      screen.getByRole('button', { name: 'Send recovery email' }),
    );
    expect(screen.getByRole('button', { name: 'Working…' })).toBeDisabled();
    expect(send).toHaveBeenCalledTimes(1);
    release(json({ detail: 'If eligible, an email has been sent.' }, 202));
    expect(await screen.findByRole('status')).toHaveTextContent('If eligible');
  });
});

it('never replays a pending account write with a different account after a late 401', async () => {
  const credentials = makeSession();
  credentials.set({ access: 'first', refresh: 'first' });
  const initialScope = credentials.scope();
  credentials.set({ access: 'rotated', refresh: 'rotated' });
  expect(credentials.scope()).toBe(initialScope);
  let finish;
  const send = vi.fn(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  const client = makeAuthClient({
    origin: 'https://api.nocta.example',
    credentials,
    send,
  });
  const pending = client.request('tracks_repost_update', {
    parameters: { id: 'track-id' },
  });
  const failure = expect(pending).rejects.toMatchObject({ status: 401 });
  credentials.forget();
  credentials.set({ access: 'second', refresh: 'second' });
  finish(json({}, 401));
  await failure;
  expect(send).toHaveBeenCalledTimes(1);
  expect(credentials.read().access).toBe('second');
  expect(credentials.scope()).not.toBe(initialScope);
});
