import { useEffect, useState } from 'react';
import { QueryClientProvider } from '@tanstack/react-query';
import { createQueryCache } from './query';
import { PlayerProvider } from '../features/playback/Player';
import { session } from '../authentication/session';
export function Environment({ children }) {
  const [cache] = useState(createQueryCache);
  useEffect(() => {
    let previous = session.read();
    return session.listen(() => {
      const next = session.read();
      if (!next || !previous) {
        void cache.cancelQueries();
        cache.clear();
      }
      previous = next;
    });
  }, [cache]);
  return (
    <QueryClientProvider client={cache}>
      <PlayerProvider cache={cache}>{children}</PlayerProvider>
    </QueryClientProvider>
  );
}
