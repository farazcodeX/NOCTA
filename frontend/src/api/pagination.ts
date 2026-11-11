/** Follow backend cursors unchanged, and never forward credentials off-origin. */
export function trustedPaginationUrl(
  next: string | null,
  apiOrigin: string,
): string | null {
  if (next === null) return null;
  const url = new URL(next, apiOrigin);
  if (
    url.origin !== apiOrigin ||
    url.username ||
    url.password ||
    !url.pathname.startsWith('/api/v1/')
  )
    throw new Error('Untrusted pagination URL.');
  return url.href;
}
