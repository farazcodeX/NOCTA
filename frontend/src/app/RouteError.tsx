import { Link, useRouteError, isRouteErrorResponse } from 'react-router-dom';
import { ErrorState } from '../shared/ui/Feedback';
export function RouteError() {
  const error = useRouteError();
  return (
    <main className="standalone-state">
      <ErrorState
        title={
          isRouteErrorResponse(error) && error.status === 404
            ? 'Page not found'
            : 'Unable to open this page'
        }
        description="Return home to continue."
      />
      <Link to="/">Back to home</Link>
    </main>
  );
}
export function NotFound() {
  return (
    <div className="stack">
      <ErrorState
        title="Page not found"
        description="This page is unavailable. Return home to continue."
      />
      <Link to="/">Back to home</Link>
    </div>
  );
}
