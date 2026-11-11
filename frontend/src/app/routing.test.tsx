import { render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { afterEach, describe, expect, it } from 'vitest';
import { createRoutes } from './router';
import { ProtectedRoute } from '../auth/ProtectedRoute';
import { sessionStore } from '../auth/session';

afterEach(() => sessionStore.clear());
describe('route foundations', () => {
  it('renders the shell without fixture catalog content', async () => {
    render(
      <RouterProvider
        router={createMemoryRouter(createRoutes(), { initialEntries: ['/'] })}
      />,
    );
    expect(await screen.findByRole('main')).toBeVisible();
    expect(screen.getByText('A home for your sound.')).toBeInTheDocument();
    expect(screen.queryByText('Neon Streets')).not.toBeInTheDocument();
    expect(
      screen.getByRole('navigation', { name: 'Primary' }),
    ).toBeInTheDocument();
  });
  it('offers a real fallback instead of empty future feature pages', async () => {
    render(
      <RouterProvider
        router={createMemoryRouter(createRoutes(), {
          initialEntries: ['/search'],
        })}
      />,
    );
    expect(await screen.findByText('Page not found')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Back to home' })).toHaveAttribute(
      'href',
      '/',
    );
  });
  it('does not expose an authenticated outlet without in-memory credentials', () => {
    render(
      <RouterProvider
        router={createMemoryRouter(
          [
            {
              element: <ProtectedRoute />,
              children: [{ path: '/private', element: <p>Private outlet</p> }],
            },
          ],
          { initialEntries: ['/private'] },
        )}
      />,
    );
    expect(screen.getByText('Sign-in required')).toBeVisible();
    expect(screen.queryByText('Private outlet')).not.toBeInTheDocument();
  });
  it('prepares authenticated outlets while leaving authorization to the backend', () => {
    sessionStore.replace({ access: 'sample', refresh: 'sample' });
    render(
      <RouterProvider
        router={createMemoryRouter(
          [
            {
              element: <ProtectedRoute />,
              children: [{ path: '/private', element: <p>Private outlet</p> }],
            },
          ],
          { initialEntries: ['/private'] },
        )}
      />,
    );
    expect(screen.getByText('Private outlet')).toBeVisible();
  });
});
