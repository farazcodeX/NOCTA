import { QueryClient } from '@tanstack/react-query';
import { RequestFailure } from '../services/failure';
export function createQueryCache() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 20_000,
        gcTime: 300_000,
        refetchOnWindowFocus: false,
        retry: (attempt, error) =>
          attempt < 1 &&
          error instanceof RequestFailure &&
          [500, 502, 503, 504].includes(error.status) &&
          error.waitSeconds === null,
      },
      mutations: { retry: false },
    },
  });
}
