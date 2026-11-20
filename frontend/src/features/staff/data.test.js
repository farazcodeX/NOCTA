import { describe, expect, it, vi } from 'vitest';
import { makeSession } from '../../authentication/session';
import { RequestFailure } from '../../services/failure';
import { createStaffRequest } from './data';

function context() {
  const credentials = makeSession();
  credentials.set({ access: 'ordinary-access', refresh: 'ordinary-refresh' });
  const transport = vi.fn().mockResolvedValue({ confirmed: true });
  const expired = vi.fn();
  const denied = vi.fn();
  const request = createStaffRequest({
    scope: credentials.scope(),
    credentials,
    transport,
    expired,
    denied,
  });
  return { credentials, transport, expired, denied, request };
}

describe('staff credential boundary', () => {
  it('accepts only staff workspace operations under the captured ordinary session scope', async () => {
    const { request, credentials, transport } = context();
    await expect(request('staff_roles_create')).rejects.toThrow();
    await expect(request('appeals_list')).rejects.toThrow();
    expect(transport).not.toHaveBeenCalled();
    await expect(request('staff_cases_list')).resolves.toEqual({
      confirmed: true,
    });
    credentials.forget();
    credentials.set({ access: 'other-access', refresh: 'other-refresh' });
    await expect(request('staff_cases_list')).rejects.toThrow();
    expect(transport).toHaveBeenCalledTimes(1);
  });

  it('drops expired staff access, treats lost read permissions differently from a denied decision, and never retries', async () => {
    const { request, expired, denied, transport, credentials } = context();
    const call = (operation, status, options, code) => {
      transport.mockRejectedValueOnce(new RequestFailure({ status, code }));
      return expect(request(operation, options)).rejects.toMatchObject({
        status,
      });
    };
    await call('staff_cases_list', 403, undefined, 'staff_mfa_required');
    expect(expired).toHaveBeenCalledTimes(1);
    await call('staff_appeals_decide_create', 403, { payload: {} });
    expect(denied).not.toHaveBeenCalled();
    await call('staff_audit_list', 403);
    expect(denied).toHaveBeenCalledTimes(1);
    await call('staff_audit_list', 401);
    expect(credentials.read()).toBeNull();
    expect(transport).toHaveBeenCalledTimes(4);
  });

  it('shares Retry-After across the workspace without issuing another request', async () => {
    const { request, transport } = context();
    const now = vi.spyOn(Date, 'now').mockReturnValue(1000);
    transport.mockRejectedValueOnce(
      new RequestFailure({ status: 429, waitSeconds: 3 }),
    );
    await expect(request('staff_cases_list')).rejects.toMatchObject({
      status: 429,
    });
    now.mockReturnValue(2000);
    await expect(request('staff_audit_list')).rejects.toMatchObject({
      status: 429,
      waitSeconds: 2,
    });
    expect(transport).toHaveBeenCalledTimes(1);
    now.mockReturnValue(4000);
    await expect(request('staff_audit_list')).resolves.toEqual({
      confirmed: true,
    });
    expect(transport).toHaveBeenCalledTimes(2);
  });
});
