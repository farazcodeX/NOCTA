export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;
  readonly requestId: string | null;
  readonly retryAfterSeconds: number | null;
  constructor(
    status: number,
    code: string,
    message: string,
    details: unknown,
    requestId: string | null,
    retryAfterSeconds: number | null,
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}
export function parseRetryAfter(
  value: string | null,
  now = Date.now(),
): number | null {
  if (!value) return null;
  const seconds = /^\d+$/.test(value)
    ? Number(value)
    : (Date.parse(value) - now) / 1000;
  return Number.isFinite(seconds) ? Math.max(0, Math.ceil(seconds)) : null;
}
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}
export async function errorFromResponse(response: Response) {
  let data: unknown;
  if (response.headers.get('Content-Type')?.includes('json')) {
    try {
      data = await response.clone().json();
    } catch {
      /* Broken/proxy JSON uses the safe generic message below. */
    }
  }
  const envelope = isRecord(data) && isRecord(data.error) ? data.error : null;
  return new ApiError(
    response.status,
    typeof envelope?.code === 'string' ? envelope.code : 'request_failed',
    typeof envelope?.message === 'string'
      ? envelope.message
      : 'Unable to complete this request. Please try again.',
    envelope?.details,
    response.headers.get('X-Request-ID'),
    parseRetryAfter(response.headers.get('Retry-After')),
  );
}
