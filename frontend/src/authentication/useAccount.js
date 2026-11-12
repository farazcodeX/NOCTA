import { useSyncExternalStore } from 'react';
import { useQuery } from '@tanstack/react-query';
import { session } from './session';
import { authClient } from './client';
export function useAccount() {
  const pair = useSyncExternalStore(session.listen, session.read, () => null);
  const query = useQuery({
    queryKey: ['account'],
    queryFn: ({ signal }) => authClient().request('me_retrieve', { signal }),
    enabled: !!pair,
    retry: false,
    staleTime: 0,
    refetchOnWindowFocus: true,
  });
  return { ...query, signedIn: !!pair };
}
