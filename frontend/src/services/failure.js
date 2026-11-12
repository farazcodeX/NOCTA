export class RequestFailure extends Error {
  constructor({ status, code, message, details, requestId, waitSeconds }) {
    super(message);
    this.name = 'RequestFailure';
    this.receivedAt = Date.now();
    Object.assign(this, { status, code, details, requestId, waitSeconds });
  }
}
export async function decodeFailure(response) {
  let envelope;
  if (response.headers.get('content-type')?.includes('json')) {
    try {
      const json = await response.json();
      if (json && typeof json.error === 'object' && json.error !== null)
        envelope = json.error;
    } catch {
      /* Ingress errors need safe text, never proxy HTML. */
    }
  }
  const retry = response.headers.get('retry-after');
  const wait =
    retry &&
    (/^\d+$/.test(retry)
      ? Number(retry)
      : (Date.parse(retry) - Date.now()) / 1000);
  return new RequestFailure({
    status: response.status,
    code: typeof envelope?.code === 'string' ? envelope.code : 'request_failed',
    message:
      typeof envelope?.message === 'string'
        ? envelope.message
        : 'This request could not be completed. Please try again.',
    details: envelope?.details,
    requestId: response.headers.get('x-request-id'),
    waitSeconds:
      retry && Number.isFinite(wait) ? Math.max(0, Math.ceil(wait)) : null,
  });
}
