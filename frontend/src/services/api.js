import { sendRequest } from './send';
import contract from './operations.json';
import { apiOrigin } from './origin';
import { decodeFailure } from './failure';
import { session } from '../authentication/session';

/** Operation names and templates are read from the backend schema, not handwritten endpoints. */
export function makeApi({ origin, credentials = session, send = sendRequest }) {
  return async function request(
    operationName,
    {
      parameters = {},
      query = {},
      payload,
      signal,
      idempotencyKey,
      responseType = 'json',
      onUploadProgress,
    } = {},
  ) {
    const operation = contract.operations[operationName];
    if (!operation) throw new Error('Unknown backend operation.');
    if (
      responseType !== 'json' &&
      !(
        responseType === 'image' &&
        [
          'tracks_artwork_retrieve',
          'playlists_artwork_retrieve',
          'users_avatar_retrieve',
        ].includes(operationName)
      )
    )
      throw new Error('Unsupported response type.');
    let path = operation.path;
    const expected = [...path.matchAll(/\{([^}]+)\}/g)].map(
      (match) => match[1],
    );
    if (Object.keys(parameters).some((key) => !expected.includes(key)))
      throw new Error('Unexpected path parameter.');
    for (const key of expected) {
      if (parameters[key] === undefined || parameters[key] === null)
        throw new Error(`Missing path parameter: ${key}`);
      const value = String(parameters[key]);
      if (value === '.' || value === '..')
        throw new Error('Invalid path parameter.');
      path = path.replace(`{${key}}`, encodeURIComponent(value));
    }
    const url = new URL(path, origin);
    const allowedQuery = operation.parameters
      .filter((param) => param.location === 'query')
      .map((param) => param.name);
    for (const [name, value] of Object.entries(query)) {
      if (!allowedQuery.includes(name))
        throw new Error(`Unknown query parameter: ${name}`);
      if (name === 'ticket')
        throw new Error('Playback tickets are restricted to audio sources.');
      if (value !== undefined && value !== null)
        url.searchParams.set(name, String(value));
    }
    if (url.origin !== origin || !url.pathname.startsWith('/api/v1/'))
      throw new Error('Request left the trusted API.');
    const headers = new Headers({
      Accept: responseType === 'image' ? '*/*' : 'application/json',
    });
    const tokens = credentials.read();
    if (tokens) headers.set('Authorization', `Bearer ${tokens.access}`);
    if (idempotencyKey) headers.set('Idempotency-Key', idempotencyKey);
    const isForm =
      typeof FormData !== 'undefined' && payload instanceof FormData;
    if (payload !== undefined && !isForm)
      headers.set('Content-Type', 'application/json');
    if (
      onUploadProgress &&
      (operationName !== 'uploads_content_update' ||
        !isForm ||
        typeof onUploadProgress !== 'function')
    )
      throw new Error(
        'Progress is only supported for multipart audio transfer.',
      );
    const response = await send(url, {
      ...(onUploadProgress ? { onUploadProgress } : {}),
      method: operation.method,
      credentials: 'omit',
      headers,
      signal,
      body:
        payload === undefined
          ? undefined
          : isForm
            ? payload
            : JSON.stringify(payload),
    });
    if (!response.ok) throw await decodeFailure(response);
    if (response.status === 204 || operation.method === 'HEAD')
      return undefined;
    if (responseType === 'image') {
      if (
        !/^image\/(png|jpeg|webp|gif)(;|$)/i.test(
          response.headers.get('content-type') || '',
        )
      )
        throw new Error('Expected safe raster artwork.');
      return response.blob();
    }
    if (!response.headers.get('content-type')?.includes('json'))
      throw new Error('Expected JSON from this API operation.');
    return response.json();
  };
}
let instance;
export function getApi() {
  return (instance ??= makeApi({
    origin: apiOrigin(import.meta.env.VITE_API_ORIGIN, window.location.origin),
  }));
}
