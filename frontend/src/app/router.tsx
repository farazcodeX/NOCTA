import { createBrowserRouter, type RouteObject } from 'react-router-dom';
import { AppShell } from '../layouts/AppShell';
import { RouteError, NotFound } from './RouteError';
import HomePage from '../features/home/HomePage';
import { Skeleton } from '../shared/ui/Feedback';

export function createRoutes(): RouteObject[] {
  return [
    {
      element: <AppShell />,
      errorElement: <RouteError />,
      children: [
        { index: true, element: <HomePage /> },
        { path: '*', element: <NotFound /> },
      ],
    },
    ...(import.meta.env.DEV
      ? [
          {
            hydrateFallbackElement: (
              <Skeleton label="Loading design preview" variant="row" />
            ),
            lazy: async () => ({
              Component: (await import('../features/foundation/PreviewShell'))
                .default,
            }),
            children: [
              {
                path: '/design-preview',
                lazy: async () => ({
                  Component: (
                    await import('../features/foundation/DesignPreviewPage')
                  ).default,
                }),
              },
            ],
          },
          {
            path: '/design-system',
            hydrateFallbackElement: (
              <Skeleton label="Loading design system" variant="row" />
            ),
            lazy: async () => ({
              Component: (
                await import('../features/foundation/DesignSystemPage')
              ).default,
            }),
            errorElement: <RouteError />,
          },
        ]
      : []),
  ];
}
export const router = () => createBrowserRouter(createRoutes());
