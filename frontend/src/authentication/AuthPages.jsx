import { NotificationPreferences } from '../features/notifications/NotificationPreferences';
import { useEffect, useRef, useState } from 'react';
import {
  Link,
  Navigate,
  useNavigate,
  useOutletContext,
  useSearchParams,
  useLocation,
} from 'react-router-dom';
import { Field } from '../components/Fields';
import { session } from './session';
import { ProfileEditor } from './ProfileEditor';
import { authClient, safeDestination } from './client';

const modes = {
  'sign-in': {
    title: 'Welcome back.',
    description: 'Your sound. Your space. Sign in to NOCTA.',
    action: 'Sign in',
    operation: 'auth_login_create',
    fields: ['username', 'password'],
  },
  register: {
    title: 'Find your place.',
    description: 'Create your NOCTA account.',
    action: 'Create account',
    operation: 'auth_register_create',
    fields: ['username', 'email', 'password', 'password_confirm'],
  },
  verify: {
    title: 'Check your inbox.',
    description:
      'Paste the verification token from your email to verify your account.',
    action: 'Verify email',
    operation: 'auth_verification_confirm_create',
    fields: ['token'],
  },
  'forgot-password': {
    title: 'Let’s get you back.',
    description:
      'We’ll email recovery instructions if your account is eligible.',
    action: 'Send recovery email',
    operation: 'auth_password_reset_create',
    fields: ['email'],
  },
  'reset-password': {
    title: 'A fresh start.',
    description:
      'Paste the reset token from your email and choose a new password.',
    action: 'Reset password',
    operation: 'auth_password_reset_confirm_create',
    fields: ['token', 'password', 'password_confirm'],
  },
};
const labels = {
  username: 'Username',
  email: 'Email',
  password: 'Password',
  password_confirm: 'Confirm password',
  token: 'Email token',
};
export function PasswordField({ label, ...props }) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="password-field">
      <Field label={label} {...props} type={visible ? 'text' : 'password'} />
      <button
        className="password-toggle"
        type="button"
        aria-label={`${visible ? 'Hide' : 'Show'} ${label.toLowerCase()}`}
        aria-pressed={visible}
        onClick={() => setVisible(!visible)}
      >
        {visible ? 'Hide' : 'Show'}
      </button>
    </div>
  );
}
export function validateAuth(mode, values) {
  const errors = {};
  for (const name of modes[mode].fields)
    if (!values[name]?.trim()) errors[name] = 'This field is required.';
  if (values.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email))
    errors.email = 'Enter a valid email address.';
  if (mode !== 'sign-in' && values.password) {
    if (values.password.length < 8)
      errors.password = 'Use at least 8 characters.';
    if (values.password !== values.password_confirm)
      errors.password_confirm = 'Passwords do not match.';
  }
  if (values.token && !/^[A-Za-z0-9_-]{32,128}$/.test(values.token))
    errors.token = 'Paste the complete token from your email.';
  return errors;
}
function safeError(error, mode) {
  if (error.status === 429)
    return 'Too many attempts. Please wait before trying again.';
  if (error.status === 401)
    return 'Sign-in failed. Check your username and password. Inactive or restricted accounts may need support.';
  if (error.status === 403)
    return 'This action is not available for your account. Contact support if you need help.';
  if (error.status === 400 && ['verify', 'reset-password'].includes(mode))
    return 'The token is invalid, expired or already used. Request a new email.';
  if (error.status === 400)
    return 'Please check the highlighted fields and try again.';
  return 'We couldn’t complete the request. Please try again.';
}
export default function AuthPage({ mode }) {
  const config = modes[mode];
  const [params] = useSearchParams();
  const location = useLocation();
  const navigate = useNavigate();
  const [values, setValues] = useState({});
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState(location.state?.notice || '');
  const [success, setSuccess] = useState(false);
  const [busy, setBusy] = useState(false);
  const [until, setUntil] = useState(0);
  const [resendUntil, setResendUntil] = useState(0);
  const [now, setNow] = useState(Date.now);
  const lock = useRef(false);
  const feedback = useRef(null);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    if (message) feedback.current?.focus();
  }, [message]);
  const remaining = Math.max(0, Math.ceil((until - now) / 1000));
  const resendRemaining = Math.max(
    remaining,
    Math.ceil((resendUntil - now) / 1000),
  );
  async function submit(event, resend = false) {
    event.preventDefault();
    if (lock.current || remaining || (resend && resendRemaining > 0)) return;
    const invalid = resend
      ? !values.email
        ? { email: 'Enter your email address to request a token.' }
        : {}
      : validateAuth(mode, values);
    setErrors(invalid);
    setMessage('');
    setSuccess(false);
    if (Object.keys(invalid).length) {
      setMessage('Please check the highlighted fields.');
      return;
    }
    lock.current = true;
    setBusy(true);
    try {
      const client = authClient();
      if (resend) {
        await client.anonymous('auth_verification_resend_create', {
          payload: { email: values.email },
        });
        setResendUntil(Date.now() + 60000);
        setMessage(
          'If eligible, an email has been sent. Check your inbox and spam folder.',
        );
      } else if (mode === 'sign-in') {
        await client.login({
          username: values.username.trim(),
          password: values.password,
        });
        navigate(safeDestination(params.get('returnTo')), { replace: true });
      } else {
        const payload = Object.fromEntries(
          config.fields.map((name) => [
            name,
            name.startsWith('password') ? values[name] : values[name].trim(),
          ]),
        );
        await client.anonymous(config.operation, { payload });
        if (mode === 'register') {
          navigate('/auth/verify', {
            replace: true,
            state: {
              notice: 'Account created. Request a verification email below.',
            },
          });
          return;
        }
        if (mode === 'reset-password') session.forget();
        setSuccess(true);
        setValues((current) => ({ email: current.email }));
        setMessage(
          mode === 'forgot-password'
            ? 'If eligible, an email has been sent. Check your inbox and spam folder.'
            : mode === 'verify'
              ? 'Email verified. You can sign in now.'
              : 'Password reset. Sign in with your new password.',
        );
        if (mode === 'forgot-password') setUntil(Date.now() + 60000);
      }
    } catch (error) {
      const details = {};
      if (
        error.status === 400 &&
        error.details &&
        typeof error.details === 'object'
      ) {
        for (const name of [...config.fields, 'email']) {
          const detail = error.details[name];
          if (
            Array.isArray(detail) &&
            detail.every((item) => typeof item === 'string')
          )
            details[name] = detail.join(' ');
        }
      }
      setErrors(details);
      setMessage(safeError(error, mode));
      if (error.status === 429)
        setUntil(Date.now() + Math.max(1, error.waitSeconds ?? 60) * 1000);
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  const fields = success && mode !== 'forgot-password' ? [] : config.fields;
  return (
    <section className="auth-layout" aria-labelledby="auth-title">
      <div className="auth-intro">
        <small>NOCTA · ACCOUNT ACCESS</small>
        <h1 id="auth-title">{config.title}</h1>
        <p>{config.description}</p>
        <p className="auth-session-note">
          For your privacy, signing in lasts only in this tab. Reloading signs
          you out.
        </p>
      </div>
      <div className="auth-form-wrap">
        <form
          className="auth-form"
          noValidate
          onSubmit={submit}
          aria-busy={busy}
        >
          <div
            ref={feedback}
            tabIndex={-1}
            role={success ? 'status' : 'alert'}
            className="auth-feedback"
          >
            {message}
          </div>
          {fields.map((name) => {
            const Component = name.startsWith('password')
              ? PasswordField
              : Field;
            return (
              <Component
                key={name}
                label={labels[name]}
                name={name}
                value={values[name] ?? ''}
                onChange={(event) =>
                  setValues({ ...values, [name]: event.target.value })
                }
                type={name === 'email' ? 'email' : 'text'}
                autoComplete={
                  name === 'password'
                    ? mode === 'sign-in'
                      ? 'current-password'
                      : 'new-password'
                    : name === 'password_confirm'
                      ? 'new-password'
                      : name === 'token'
                        ? 'off'
                        : name
                }
                autoCapitalize="none"
                spellCheck={false}
                maxLength={
                  name.startsWith('password') || name === 'token'
                    ? 128
                    : name === 'username'
                      ? 150
                      : 254
                }
                invalid={!!errors[name]}
                help={
                  errors[name] ||
                  (name === 'password' && mode !== 'sign-in'
                    ? 'At least 8 characters. Avoid common, entirely numeric passwords or passwords similar to your account details.'
                    : undefined)
                }
              />
            );
          })}
          {fields.length > 0 && (
            <button
              className="action action-accent auth-submit"
              disabled={busy || remaining > 0}
            >
              {busy
                ? 'Working…'
                : remaining
                  ? `Try again in ${remaining}s`
                  : config.action}
            </button>
          )}
        </form>
        {mode === 'verify' && !success && (
          <form
            className="auth-resend"
            onSubmit={(event) => submit(event, true)}
          >
            <Field
              label="Email for verification"
              type="email"
              autoComplete="email"
              value={values.email ?? ''}
              onChange={(event) =>
                setValues({ ...values, email: event.target.value })
              }
              invalid={!!errors.email}
              help={errors.email}
            />
            <button className="action" disabled={busy || resendRemaining > 0}>
              {resendRemaining > 0
                ? `Resend in ${resendRemaining}s`
                : 'Send verification email'}
            </button>
          </form>
        )}
        <nav className="auth-links" aria-label="Account access">
          {mode !== 'sign-in' && (
            <Link to="/auth/sign-in">Back to sign in</Link>
          )}
          {mode === 'sign-in' && (
            <>
              <Link to="/auth/register">Create an account</Link>
              <Link to="/auth/forgot-password">Forgot password?</Link>
              <Link to="/auth/verify">Verify your email</Link>
              <Link to="/review-access">Restricted review access</Link>
            </>
          )}
          {mode === 'forgot-password' && (
            <Link to="/auth/reset-password">Already have a reset token?</Link>
          )}
        </nav>
      </div>
    </section>
  );
}
export function AccountPage() {
  const profile = useOutletContext();
  const editorDirty = useRef(false);
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  async function logout() {
    if (busy) return;
    if (
      editorDirty.current &&
      !window.confirm('Leave the profile editor and sign out?')
    )
      return;
    setBusy(true);
    try {
      await authClient().logout();
      navigate('/auth/sign-in', { replace: true });
    } catch {
      navigate('/auth/sign-in', {
        replace: true,
        state: {
          notice:
            'Signed out on this device. Server revocation could not be confirmed.',
        },
      });
    } finally {
      setBusy(false);
    }
  }
  if (!profile) return <Navigate to="/auth/sign-in" replace />;
  return (
    <section className="auth-layout">
      <div className="auth-intro">
        <small>YOUR NOCTA</small>
        <h1>Welcome, {profile.username}.</h1>
        <p>Your account is connected.</p>
        <Link className="discovery-link" to="/studio">
          Creator Studio
        </Link>
        <Link className="discovery-link" to="/safety">
          Safety Center
        </Link>
        {!profile.private && (
          <Link
            className="discovery-link"
            to={`/profiles/${encodeURIComponent(profile.username)}`}
          >
            View public profile
          </Link>
        )}
        <Link className="discovery-link" to="/feed">
          Following activity
        </Link>
      </div>
      <div className="auth-form">
        <p>{profile.email}</p>
        <p>
          {profile.verified
            ? 'Email verified'
            : 'Your email is not verified yet.'}
        </p>
        {!profile.verified && <Link to="/auth/verify">Verify email</Link>}
        <ProfileEditor
          key={`${session.scope()}:${profile.id}`}
          scope={session.scope()}
          profile={profile}
          dirtyRef={editorDirty}
        />
        <button className="action" disabled={busy} onClick={logout}>
          Sign out
        </button>
      </div>
      <NotificationPreferences />
    </section>
  );
}
