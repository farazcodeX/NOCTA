import { render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { afterEach, describe, expect, it } from 'vitest';
import { routeTree } from './route-tree';
import { AccessBoundary } from '../authentication/AccessBoundary';
import { session } from '../authentication/session';
afterEach(() => session.forget());
describe('application routes and access foundations', () => {
  it('renders an honest shell with no fabricated live music', async () => {
    render(
      <RouterProvider
        router={createMemoryRouter(routeTree(), { initialEntries: ['/'] })}
      />,
    );
    expect(await screen.findByRole('main')).toBeVisible();
    expect(screen.getByText('Make room for new favorites')).toBeVisible();
    expect(screen.queryByText('Neon Streets')).not.toBeInTheDocument();
  });
  it('uses a working fallback for unimplemented and unknown paths', async () => {
    render(
      <RouterProvider
        router={createMemoryRouter(routeTree(), {
          initialEntries: ['/search'],
        })}
      />,
    );
    expect(await screen.findByText('Page not found')).toBeVisible();
    expect(screen.getByRole('link', { name: 'Back to home' })).toHaveAttribute(
      'href',
      '/',
    );
  });
  it('does not expose the protected outlet without a session', () => {
    render(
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
      />,
    );
    expect(screen.getByText('Sign-in required')).toBeVisible();
    expect(screen.queryByText('Protected content')).not.toBeInTheDocument();
  });
  it('prepares an authenticated outlet without asserting server authorization', () => {
    session.set({ access: 'sample', refresh: 'sample' });
    render(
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
      />,
    );
    expect(screen.getByText('Protected content')).toBeVisible();
  });
});
