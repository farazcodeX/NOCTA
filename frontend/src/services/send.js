/** Fetch-compatible multipart progress transport; URL/auth policy remains in makeApi. */
export function sendRequest(url, options) {
  if (!options.onUploadProgress) return fetch(url, options);
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const abort = () => xhr.abort();
    const cleanup = () => options.signal?.removeEventListener('abort', abort);
    if (options.signal?.aborted) {
      reject(new DOMException('Request aborted.', 'AbortError'));
      return;
    }
    xhr.open(options.method, String(url));
    xhr.withCredentials = false;
    options.headers.forEach((value, name) => xhr.setRequestHeader(name, value));
    xhr.upload.onprogress = (event) =>
      options.onUploadProgress({
        loaded: event.loaded,
        total: event.lengthComputable ? event.total : null,
      });
    xhr.onerror = () => {
      cleanup();
      reject(new TypeError('The file transfer could not be confirmed.'));
    };
    xhr.onabort = () => {
      cleanup();
      reject(new DOMException('Request aborted.', 'AbortError'));
    };
    xhr.onload = () => {
      cleanup();
      if (
        xhr.responseURL &&
        new URL(xhr.responseURL).origin !== new URL(url).origin
      ) {
        reject(new Error('Response left the trusted API.'));
        return;
      }
      try {
        const headers = new Headers();
        xhr
          .getAllResponseHeaders()
          .trim()
          .split(/[\r\n]+/)
          .filter(Boolean)
          .forEach((line) => {
            const index = line.indexOf(':');
            if (index > 0)
              headers.append(
                line.slice(0, index),
                line.slice(index + 1).trim(),
              );
          });
        resolve(
          new Response(
            [204, 205, 304].includes(xhr.status) ? null : xhr.responseText,
            {
              status: xhr.status,
              headers,
            },
          ),
        );
      } catch (error) {
        reject(error);
      }
    };
    options.signal?.addEventListener('abort', abort, { once: true });
    xhr.send(options.body);
  });
}
