import { Navigate, Outlet } from 'react-router-dom';
import Discover from '../features/discovery/Discover';
import PlaylistDetail from '../features/library/PlaylistDetail';
import TrackDetail from '../features/track/TrackDetail';
import AuthPage, { AccountPage } from '../authentication/AuthPages';
import { AccessBoundary } from '../authentication/AccessBoundary';
import { ShellFrame } from '../layouts/ShellFrame';
import Welcome from '../features/home/Welcome';
import { MissingPage, RouteFailure } from './Fallback';
import { Placeholder } from '../components/Notice';
import { staffRoutes } from '../features/staff/routes';
import { deferred } from './deferred';

const loadSafety = () => import('../features/safety/Safety');
const SafetyFrame = deferred(loadSafety, 'SafetyFrame');
const SafetyOverview = deferred(loadSafety, 'SafetyOverview');
const ReportList = deferred(loadSafety, 'ReportList');
const ReportDetail = deferred(loadSafety, 'ReportDetail');
const Restrictions = deferred(loadSafety, 'Restrictions');
const AppealList = deferred(loadSafety, 'AppealList');
const AppealDetail = deferred(loadSafety, 'AppealDetail');
const ReviewAccess = deferred(
  () => import('../features/safety/ReviewAccess'),
  'ReviewAccess',
);
const loadStudio = () => import('../features/studio/Studio');
const loadEditor = () => import('../features/studio/Editor');
const StudioFrame = deferred(loadStudio, 'StudioFrame');
const StudioTracks = deferred(loadStudio, 'StudioTracks');
const StudioOverview = deferred(loadStudio, 'StudioTracks', { overview: true });
const StudioNew = deferred(loadEditor, 'StudioNew');
const StudioEditor = deferred(loadEditor, 'StudioEditor');
const Notifications = deferred(
  () => import('../features/notifications/Notifications'),
);
const Search = deferred(() => import('../features/discovery/Search'));
const Profile = deferred(() => import('../features/social/Profile'));
const Feed = deferred(() => import('../features/social/Feed'));
const Library = deferred(() => import('../features/library/Library'));
export function routeTree() {
  const pages = {
    element: <Outlet />,
    errorElement: <RouteFailure embedded />,
    hydrateFallbackElement: <Placeholder label="Loading page" />,
    children: [
      { index: true, element: <Welcome /> },
      { path: 'discover', element: <Discover /> },
      { path: 'search', lazy: Search },
      { path: 'track/:trackId', element: <TrackDetail /> },
      { path: 'playlists/:playlistId', element: <PlaylistDetail /> },
      { path: 'profiles/:username', lazy: Profile },
      ...[
        'sign-in',
        'register',
        'verify',
        'forgot-password',
        'reset-password',
      ].map((mode) => ({
        path: `auth/${mode}`,
        element: <AuthPage key={mode} mode={mode} />,
      })),
      {
        element: <AccessBoundary />,
        children: [
          { path: 'account', element: <AccountPage /> },
          staffRoutes,
          {
            path: 'safety',
            lazy: SafetyFrame,
            children: [
              { index: true, lazy: SafetyOverview },
              { path: 'reports', lazy: ReportList },
              { path: 'reports/:id', lazy: ReportDetail },
              { path: 'restrictions', lazy: Restrictions },
              { path: 'appeals', lazy: AppealList },
              { path: 'appeals/:id', lazy: AppealDetail },
            ],
          },
          { path: 'library', lazy: Library },
          { path: 'feed', lazy: Feed },
          { path: 'notifications', lazy: Notifications },
          {
            path: 'studio',
            lazy: StudioFrame,
            children: [
              { index: true, lazy: StudioOverview },
              { path: 'tracks', lazy: StudioTracks },
              { path: 'new', lazy: StudioNew },
              { path: 'tracks/:trackId', lazy: StudioEditor },
            ],
          },
        ],
      },
      { path: '*', element: <MissingPage /> },
    ],
  };
  const live = {
    element: <ShellFrame />,
    errorElement: <RouteFailure />,
    children: [pages],
  };
  const review = {
    path: '/review-access',
    lazy: ReviewAccess,
    hydrateFallbackElement: <Placeholder label="Loading review access" />,
    errorElement: <RouteFailure />,
    children: [
      { index: true, element: <Navigate replace to="restrictions" /> },
      { path: 'restrictions', lazy: Restrictions },
      { path: 'appeals', lazy: AppealList },
      { path: 'appeals/:id', lazy: AppealDetail },
    ],
  };
  if (!import.meta.env.DEV) return [review, live];
  return [
    review,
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
