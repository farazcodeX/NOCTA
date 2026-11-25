import { Link } from 'react-router-dom';
import { BlankState } from '../components/Notice';
export function MissingPage() {
  return (
    <div className="column">
      <BlankState heading="Page not found">
        This page is unavailable. You can return home.
      </BlankState>
      <Link to="/">Back to home</Link>
    </div>
  );
}
export function RouteFailure({ embedded = false }) {
  const Container = embedded ? 'section' : 'main';
  return (
    <Container className={embedded ? 'column' : 'standalone'}>
      <BlankState error heading="Unable to open this page">
        Return home and try again.
      </BlankState>
      {embedded && (
        <button
          className="action action-subtle"
          type="button"
          onClick={() => window.location.reload()}
        >
          Reload page
        </button>
      )}
      <Link to="/">Back to home</Link>
    </Container>
  );
}
