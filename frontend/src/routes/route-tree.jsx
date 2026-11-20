import {
  SafetyFrame,
  SafetyOverview,
  ReportList,
  ReportDetail,
  Restrictions,
  AppealList,
  AppealDetail,
} from '../features/safety/Safety';
import { ReviewAccess } from '../features/safety/ReviewAccess';
import { Navigate } from 'react-router-dom';
import { StudioFrame, StudioTracks } from '../features/studio/Studio';
import { StudioNew, StudioEditor } from '../features/studio/Editor';
import Notifications from '../features/notifications/Notifications';
import Profile from '../features/social/Profile';
import Feed from '../features/social/Feed';
import Library from '../features/library/Library';
import PlaylistDetail from '../features/library/PlaylistDetail';
import TrackDetail from '../features/track/TrackDetail';
import Discover from '../features/discovery/Discover';
import Search from '../features/discovery/Search';
import AuthPage, { AccountPage } from '../authentication/AuthPages';
import { AccessBoundary } from '../authentication/AccessBoundary';
import { ShellFrame } from '../layouts/ShellFrame';
import Welcome from '../features/home/Welcome';
import { MissingPage, RouteFailure } from './Fallback';
import { Placeholder } from '../components/Notice';
import { staffRoutes } from '../features/staff/routes';
export function routeTree() {
  const live = {
    element: <ShellFrame />,
    errorElement: <RouteFailure />,
    children: [
      { index: true, element: <Welcome /> },
      { path: 'discover', element: <Discover /> },
      { path: 'search', element: <Search /> },
      { path: 'track/:trackId', element: <TrackDetail /> },
      { path: 'playlists/:playlistId', element: <PlaylistDetail /> },
      { path: 'profiles/:username', element: <Profile /> },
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
            element: <SafetyFrame />,
            children: [
              { index: true, element: <SafetyOverview /> },
              { path: 'reports', element: <ReportList /> },
              { path: 'reports/:id', element: <ReportDetail /> },
              { path: 'restrictions', element: <Restrictions /> },
              { path: 'appeals', element: <AppealList /> },
              { path: 'appeals/:id', element: <AppealDetail /> },
            ],
          },
          { path: 'library', element: <Library /> },
          { path: 'feed', element: <Feed /> },
          { path: 'notifications', element: <Notifications /> },
          {
            path: 'studio',
            element: <StudioFrame />,
            children: [
              { index: true, element: <StudioTracks overview /> },
              { path: 'tracks', element: <StudioTracks /> },
              { path: 'new', element: <StudioNew /> },
              { path: 'tracks/:trackId', element: <StudioEditor /> },
            ],
          },
        ],
      },
      { path: '*', element: <MissingPage /> },
    ],
  };
  const review = {
    path: '/review-access',
    element: <ReviewAccess />,
    errorElement: <RouteFailure />,
    children: [
      { index: true, element: <Navigate replace to="restrictions" /> },
      { path: 'restrictions', element: <Restrictions /> },
      { path: 'appeals', element: <AppealList /> },
      { path: 'appeals/:id', element: <AppealDetail /> },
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
