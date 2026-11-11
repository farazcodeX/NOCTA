import { useSyncExternalStore } from 'react';
import { Outlet } from 'react-router-dom';
import { sessionStore } from './session';
import { EmptyState } from '../shared/ui/Feedback';

/** Foundation only: does not pretend that presence of a token proves authorization. */
export function ProtectedRoute() {
  const session = useSyncExternalStore(
    sessionStore.subscribe,
    sessionStore.getSnapshot,
    () => null,
  );
  if (!session)
    return (
      <EmptyState
        title="Sign-in required"
        description="Account access will be available with the sign-in experience."
      />
    );
  return <Outlet />;
}
