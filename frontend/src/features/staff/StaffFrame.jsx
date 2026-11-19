import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import { QueryClientProvider } from '@tanstack/react-query';
import { createQueryCache } from '../../application/query';
import { Action } from '../../components/Action';
import { Field } from '../../components/Fields';
import { session } from '../../authentication/session';
import { useSafetyWrite } from '../safety/data';
import {
  createStaffRequest,
  sections,
  staffFailure,
  StaffContext,
  useStaff,
} from './data';
import './staff.css';

export function StaffFrame() {
  const scope = useSyncExternalStore(session.listen, session.scope);
  return <StaffSession key={scope} scope={scope} />;
}

function StaffSession({ scope }) {
  const [access, setAccess] = useState(null);
  const [notice, setNotice] = useState('');
  const write = useSafetyWrite();
  const formLock = useRef(0);
  const active = useRef(null);

  function clear(message) {
    const old = active.current;
    active.current = null;
    if (old) {
      old.controller.abort();
      void old.cache.cancelQueries();
      old.cache.clear();
    }
    setAccess(null);
    setNotice(message);
  }

  useEffect(() => {
    if (!access) return;
    const expire = () => {
      if (Date.now() >= access.expiresAt)
        clear('Staff verification expired. Verify again to continue.');
    };
    const timer = setTimeout(
      expire,
      Math.max(0, access.expiresAt - Date.now()),
    );
    document.addEventListener('visibilitychange', expire);
    return () => {
      clearTimeout(timer);
      document.removeEventListener('visibilitychange', expire);
      access.controller.abort();
      void access.cache.cancelQueries();
      access.cache.clear();
    };
  }, [access]);

  async function verify(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const payload = {
      device: String(fields.get('device')).trim(),
      password: String(fields.get('password')),
      token: String(fields.get('token')).trim(),
    };
    form.reset();
    setNotice('');
    if (
      !/^otp_totp\.totpdevice\/[0-9]+$/.test(payload.device) ||
      !/^\d{6,12}$/.test(payload.token)
    ) {
      setNotice('Enter your provisioned device identifier and current code.');
      return;
    }
    const startedAt = Date.now();
    const request = createStaffRequest({
      scope,
      expired: () => {},
      denied: () => {},
    });
    const version = ++formLock.current;
    const response = await write.run((signal) =>
      request('staff_mfa_create', { payload, signal }),
    );
    if (!response || session.scope() !== scope || version !== formLock.current)
      return;
    const capabilities = new Set(
      Array.isArray(response.capabilities) ? response.capabilities : [],
    );
    if (!sections.some(({ capability }) => capabilities.has(capability))) {
      setNotice('Your account has no Staff Console permissions.');
      return;
    }
    if (
      !Number.isInteger(response.expires_in) ||
      response.expires_in < 1 ||
      response.expires_in > 600
    ) {
      setNotice('The service could not confirm the verification window.');
      return;
    }
    const cache = createQueryCache();
    const controller = new AbortController();
    const expiresAt = startedAt + response.expires_in * 1000;
    const expired = () =>
      clear('Staff verification expired. Verify again to continue.');
    const send = createStaffRequest({
      scope,
      expired,
      denied: () => clear('Staff access changed. Verify again to continue.'),
    });
    const grant = {
      cache,
      controller,
      capabilities,
      expiresAt,
      async request(operation, options = {}) {
        if (Date.now() >= expiresAt) {
          expired();
          throw new Error('Staff verification expired.');
        }
        const signal = options.signal
          ? AbortSignal.any([options.signal, controller.signal])
          : controller.signal;
        return send(operation, { ...options, signal });
      },
    };
    active.current = grant;
    setAccess(grant);
  }

  if (!access)
    return (
      <section className="staff-page staff-verification">
        <header>
          <h1>Staff access</h1>
          <p>
            Verify with your NOCTA password and your provisioned authenticator.
          </p>
        </header>
        <form className="staff-form" onSubmit={verify}>
          <Field
            name="device"
            label="Device identifier"
            autoComplete="off"
            maxLength={100}
            required
            help="Use the identifier supplied during your staff enrollment."
          />
          <Field
            name="password"
            label="Password"
            type="password"
            autoComplete="current-password"
            maxLength={128}
            required
          />
          <Field
            name="token"
            label="Verification code"
            type="password"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={12}
            required
          />
          {notice && <p role="alert">{notice}</p>}
          {write.error && (
            <p role="alert">
              {[400, 403, 404].includes(write.error.status)
                ? 'Verification failed. Check your staff credentials and use a current code.'
                : staffFailure(write.error)}
            </p>
          )}
          <Action type="submit" disabled={write.busy || write.wait > 0}>
            {write.busy
              ? 'Verifying…'
              : write.wait
                ? `Try again in ${write.wait}s`
                : 'Verify staff access'}
          </Action>
        </form>
        <Link to="/account">Back to Account</Link>
      </section>
    );

  return (
    <QueryClientProvider client={access.cache}>
      <StaffContext.Provider value={access}>
        <section className="staff-page">
          <div className="staff-top">
            <Link to="/staff" className="staff-wordmark">
              Staff Console
            </Link>
            <Action
              tone="outline"
              onClick={() => clear('Staff workspace locked.')}
            >
              Lock workspace
            </Action>
          </div>
          <nav className="staff-nav" aria-label="Staff console">
            <NavLink end to="/staff">
              Overview
            </NavLink>
            {sections
              .filter(({ capability }) => access.capabilities.has(capability))
              .map(({ path, label }) => (
                <NavLink key={path} to={path}>
                  {label}
                </NavLink>
              ))}
          </nav>
          <Outlet />
        </section>
      </StaffContext.Provider>
    </QueryClientProvider>
  );
}

export function StaffCapability({ capability }) {
  const { capabilities } = useStaff();
  return capabilities.has(capability) ? (
    <Outlet />
  ) : (
    <section className="staff-state">
      <h1>Permission denied</h1>
      <p>Your staff access does not include this workspace.</p>
      <Link to="/staff">Return to overview</Link>
    </section>
  );
}

export function StaffOverview() {
  const { capabilities } = useStaff();
  return (
    <>
      <header className="staff-heading">
        <h1>Moderation overview</h1>
        <p>
          Choose a workspace to review cases, complaints, appeals or audit
          records.
        </p>
      </header>
      <ul className="staff-rows staff-overview">
        {sections
          .filter(({ capability }) => capabilities.has(capability))
          .map(({ path, label, description }) => (
            <li key={path}>
              <Link to={path}>{label}</Link>
              <p>{description}</p>
            </li>
          ))}
      </ul>
    </>
  );
}
