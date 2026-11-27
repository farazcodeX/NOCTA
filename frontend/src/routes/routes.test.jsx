import { render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { routeTree } from './route-tree';
import { AccessBoundary } from '../authentication/AccessBoundary';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { vi } from 'vitest';
import { session } from '../authentication/session';
beforeEach(() =>
  vi
    .spyOn(globalThis, 'fetch')
    .mockImplementation(
      async () =>
        new Response(
          JSON.stringify({ count: 0, next: null, previous: null, results: [] }),
          { headers: { 'content-type': 'application/json' } },
        ),
    ),
);
afterEach(() => session.forget());
describe('application routes and access foundations', () => {
  it('renders an honest shell with no fabricated live music', async () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <RouterProvider
          router={createMemoryRouter(routeTree(), { initialEntries: ['/'] })}
        />
      </QueryClientProvider>,
    );
    expect(await screen.findByRole('main')).toBeVisible();
    expect(await screen.findByText('No trending now yet')).toBeVisible();
    expect(screen.queryByText('Neon Streets')).not.toBeInTheDocument();
  });
  it('uses a working fallback for unimplemented and unknown paths', async () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <RouterProvider
          router={createMemoryRouter(routeTree(), {
            initialEntries: ['/not-implemented'],
          })}
        />
      </QueryClientProvider>,
    );
    expect(await screen.findByText('Page not found')).toBeVisible();
    expect(screen.getByRole('link', { name: 'Back to home' })).toHaveAttribute(
      'href',
      '/',
    );
  });
  it('redirects anonymous users without exposing protected content', () => {
    const router = createMemoryRouter(
      [
        { path: '/auth/sign-in', element: <p>Sign-in required</p> },
        {
          element: <AccessBoundary />,
          children: [{ path: '/private', element: <p>Protected content</p> }],
        },
      ],
      { initialEntries: ['/private?category=music#list'] },
    );
    render(
      <QueryClientProvider client={new QueryClient()}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    expect(
      new URLSearchParams(router.state.location.search).get('returnTo'),
    ).toBe('/private?category=music#list');
    expect(screen.getByText('Sign-in required')).toBeVisible();
    expect(screen.queryByText('Protected content')).not.toBeInTheDocument();
  });
  it('waits for server verification before exposing protected content', async () => {
    session.set({ access: 'sample', refresh: 'sample' });
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ username: 'listener' }), {
        headers: { 'content-type': 'application/json' },
      }),
    );
    render(
      <QueryClientProvider client={new QueryClient()}>
        <RouterProvider
          router={createMemoryRouter(
            [
              {
                element: <AccessBoundary />,
                children: [
                  { path: '/private', element: <p>Protected content</p> },
                ],
              },
            ],
            { initialEntries: ['/private'] },
          )}
        />
      </QueryClientProvider>,
    );
    expect(screen.getByRole('status')).toHaveTextContent(
      'Checking your session',
    );
    expect(await screen.findByText('Protected content')).toBeVisible();
  });
});
