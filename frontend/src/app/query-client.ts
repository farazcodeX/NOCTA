import { QueryClient } from '@tanstack/react-query';
import { ApiError } from '../api/errors';
export function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        gcTime: 300_000,
        refetchOnWindowFocus: false,
        retry: (failureCount, error) =>
          failureCount < 1 &&
          error instanceof ApiError &&
          [500, 502, 503, 504].includes(error.status) &&
          error.retryAfterSeconds === null,
      },
      mutations: { retry: false },
    },
  });
}
