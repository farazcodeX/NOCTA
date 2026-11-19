import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { QueryClientProvider } from '@tanstack/react-query';
import { createQueryCache } from '../../application/query';
import { Action } from '../../components/Action';
import { Appearance } from '../../components/Appearance';
import { Field } from '../../components/Fields';
import { session } from '../../authentication/session';
import {
  requestReview,
  reviewClient,
  safetyError,
  useSafetyWrite,
} from './data';
import './review.css';

export function ReviewAccess() {
  const [access, setAccess] = useState(null);
  const [expired, setExpired] = useState(false);
  const write = useSafetyWrite();
  const navigate = useNavigate();
  useEffect(() => {
    if (!access) return;
    return () => {
      void access.cache.cancelQueries();
      access.cache.clear();
    };
  }, [access]);
  function endAccess(expiredSession = false) {
    setAccess(null);
    setExpired(expiredSession);
    navigate(expiredSession ? '/review-access' : '/auth/sign-in', {
      replace: true,
    });
  }
  async function signIn(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const pending = write.run((signal) =>
      requestReview(
        {
          username: fields.get('username'),
          password: fields.get('password'),
        },
        signal,
      ),
    );
    form.reset();
    const response = await pending;
    if (!response || typeof response.access !== 'string' || !response.access)
      return;
    session.forget();
    const cache = createQueryCache();
    setAccess({ token: response.access, cache });
    setExpired(false);
    navigate('/review-access/restrictions', { replace: true });
  }
  return (
    <main className="safety-page review-page">
      <header className="review-header">
        <span>NOCTA</span>
        <details>
          <summary>Appearance settings</summary>
          <Appearance />
        </details>
      </header>
      {access ? (
        <QueryClientProvider client={access.cache}>
          <div className="safety-stack">
            <p role="status">
              Restricted review access. You can view your restrictions and
              appeals and submit an appeal.
            </p>
            <Action tone="outline" onClick={() => endAccess()}>
              Exit review access
            </Action>
          </div>
          <nav className="safety-nav" aria-label="Restricted review">
            <NavLink to="/review-access/restrictions">Restrictions</NavLink>
            <NavLink to="/review-access/appeals">Appeals</NavLink>
          </nav>
          <Outlet
            context={{
              scope: 'review',
              base: '/review-access',
              request: reviewClient(access.token, () => endAccess(true)),
            }}
          />
        </QueryClientProvider>
      ) : (
        <>
          <h1>Restricted review access</h1>
          <p>
            Use your NOCTA credentials to review restrictions and appeals. This
            access is limited to the review process.
          </p>
          {expired && (
            <p role="alert">
              Your review access expired. Sign in again to continue.
            </p>
          )}
          <form className="safety-form" onSubmit={signIn}>
            <Field
              label="Username"
              name="username"
              autoComplete="username"
              required
              maxLength={150}
            />
            <Field
              label="Password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              maxLength={128}
            />
            {write.error && (
              <p role="alert">
                {[400, 401, 403].includes(write.error.status)
                  ? 'Review access could not be granted. Check your credentials and try again.'
                  : safetyError(write.error)}
              </p>
            )}
            <Action type="submit" disabled={write.busy || write.wait > 0}>
              {write.busy
                ? 'Checking access…'
                : write.wait
                  ? `Try again in ${write.wait}s`
                  : 'Continue to review'}
            </Action>
          </form>
          <Link to="/auth/sign-in">Back to sign in</Link>
        </>
      )}
    </main>
  );
}
