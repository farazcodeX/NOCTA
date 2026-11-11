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
export function RouteFailure() {
  return (
    <main className="standalone">
      <BlankState error heading="Unable to open this page">
        Return home and try again.
      </BlankState>
      <Link to="/">Back to home</Link>
    </main>
  );
}
