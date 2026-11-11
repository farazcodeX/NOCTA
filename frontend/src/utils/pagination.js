export function nextPageUrl(value, origin) {
  if (!value) return null;
  const next = new URL(value, origin);
  if (
    next.origin !== origin ||
    next.username ||
    next.password ||
    !next.pathname.startsWith('/api/v1/')
  )
    throw new Error('Pagination left the trusted API.');
  return next.href;
}
