import { ShellFrame } from '../layouts/ShellFrame';
import Welcome from '../features/home/Welcome';
import { MissingPage, RouteFailure } from './Fallback';
import { Placeholder } from '../components/Notice';
export function routeTree() {
  const live = {
    element: <ShellFrame />,
    errorElement: <RouteFailure />,
    children: [
      { index: true, element: <Welcome /> },
      { path: '*', element: <MissingPage /> },
    ],
  };
  if (!import.meta.env.DEV) return [live];
  return [
    live,
    {
      path: '/design-review',
      hydrateFallbackElement: <Placeholder label="Loading design review" />,
      errorElement: <RouteFailure />,
      lazy: async () => ({
        Component: (await import('../features/review/Review')).default,
      }),
    },
    {
      path: '/style-guide',
      hydrateFallbackElement: <Placeholder label="Loading component guide" />,
      errorElement: <RouteFailure />,
      lazy: async () => ({
        Component: (await import('../features/review/StyleGuide')).default,
      }),
    },
  ];
}
