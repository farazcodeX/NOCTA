export function apiOrigin(configured, pageOrigin) {
  const url = new URL(configured?.trim() || pageOrigin);
  const loopback = (host) => ['localhost', '127.0.0.1', '[::1]'].includes(host);
  if (
    url.protocol !== 'https:' &&
    !(
      url.protocol === 'http:' &&
      loopback(url.hostname) &&
      loopback(new URL(pageOrigin).hostname)
    )
  )
    throw new Error('The API requires HTTPS except for loopback development.');
  if (
    url.username ||
    url.password ||
    url.pathname !== '/' ||
    url.search ||
    url.hash
  )
    throw new Error(
      'Configure an origin only, without credentials, path or query.',
    );
  return url.origin;
}
