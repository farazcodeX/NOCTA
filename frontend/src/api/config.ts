export function validateApiOrigin(
  value: string,
  frontendOrigin: string,
  allowLocalHttp = false,
) {
  const url = new URL(value.trim() || frontendOrigin);
  const local = ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname);
  if (
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    url.pathname !== '/'
  )
    throw new Error(
      'VITE_API_ORIGIN must contain only an origin, without a path or credentials.',
    );
  if (
    url.protocol !== 'https:' &&
    !(allowLocalHttp && local && url.protocol === 'http:')
  )
    throw new Error(
      'VITE_API_ORIGIN requires HTTPS; local development may use loopback HTTP.',
    );
  return url.origin;
}
export function getApiOrigin() {
  return validateApiOrigin(
    import.meta.env.VITE_API_ORIGIN ?? '',
    window.location.origin,
    import.meta.env.DEV ||
      ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname),
  );
}
