import { useEffect, useState } from 'react';
import { QueryClientProvider } from '@tanstack/react-query';
import { createQueryCache } from './query';
import { session } from '../authentication/session';
export function Environment({ children }) {
  const [cache] = useState(createQueryCache);
  useEffect(
    () =>
      session.listen(() => {
        void cache.cancelQueries();
        cache.clear();
      }),
    [cache],
  );
  return <QueryClientProvider client={cache}>{children}</QueryClientProvider>;
}
