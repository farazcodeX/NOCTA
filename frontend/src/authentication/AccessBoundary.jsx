import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { signInPath } from './client';
import { useAccount } from './useAccount';
export function AccessBoundary() {
  const account = useAccount();
  const location = useLocation();
  if (!account.signedIn) return <Navigate replace to={signInPath(location)} />;
  if (account.isPending) return <p role="status">Checking your session…</p>;
  if (account.isError)
    return (
      <section className="column">
        <h1>Account unavailable</h1>
        <p>
          Your account could not be verified. Access may be restricted or the
          service may be unavailable.
        </p>
        <button className="action" onClick={() => account.refetch()}>
          Try again
        </button>
      </section>
    );
  return <Outlet context={account.data} />;
}
