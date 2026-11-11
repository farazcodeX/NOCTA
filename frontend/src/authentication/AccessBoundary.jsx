import { useSyncExternalStore } from 'react';
import { Outlet } from 'react-router-dom';
import { session } from './session';
import { BlankState } from '../components/Notice';
export function AccessBoundary() {
  const credentials = useSyncExternalStore(
    session.listen,
    session.read,
    () => null,
  );
  return credentials ? (
    <Outlet />
  ) : (
    <BlankState heading="Sign-in required">
      Account access will be available with the sign-in experience.
    </BlankState>
  );
}
