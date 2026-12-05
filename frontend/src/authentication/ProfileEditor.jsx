import { useEffect, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useBlocker } from 'react-router-dom';
import { Action } from '../components/Action';
import { Field } from '../components/Fields';
import { Cover } from '../components/Media';
import { SurfaceDialog } from '../components/SurfaceDialog';
import { socialKey } from '../features/social/data';
import { authClient } from './client';
import { session } from './session';

const fields = [
  ['first_name', 'First name', 'given-name'],
  ['last_name', 'Last name', 'family-name'],
];
const avatarTypes = ['image/jpeg', 'image/png', 'image/webp'];

function AvatarPreview({ blob }) {
  const image = useRef(null);
  useEffect(() => {
    if (!blob) return;
    const url = URL.createObjectURL(blob);
    image.current.src = url;
    return () => URL.revokeObjectURL(url);
  }, [blob]);
  return blob ? (
    <div className="cover round-cover profile-avatar">
      <img ref={image} alt="Avatar preview" width="72" height="72" />
    </div>
  ) : (
    <Cover className="profile-avatar" round fallback="person" />
  );
}

export function ProfileEditor({ profile, scope, dirtyRef }) {
  const cache = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState({});
  const [avatar, setAvatar] = useState(null);
  const [errors, setErrors] = useState({});
  const [failure, setFailure] = useState('');
  const [saved, setSaved] = useState(false);
  const [pending, setPending] = useState(false);
  const [discard, setDiscard] = useState(false);
  const saveRequest = useRef(null);
  const fileInput = useRef(null);
  const firstName = useRef(null);
  const entry = useRef(null);
  const avatarKey = ['account-avatar', scope, profile.username];
  const dirty = Boolean(avatar || Object.keys(draft).length);
  const blocker = useBlocker(
    () => (dirty || pending) && session.scope() === scope,
  );
  const image = useQuery({
    queryKey: avatarKey,
    enabled: editing && !!profile.avatar_url,
    retry: false,
    queryFn: ({ signal }) =>
      authClient().request('users_avatar_retrieve', {
        parameters: { username: profile.username },
        responseType: 'image',
        signal,
      }),
  });

  useEffect(() => {
    if (editing) firstName.current?.focus();
  }, [editing]);

  useEffect(() => {
    if (blocker.state === 'blocked' && !dirty && !pending) blocker.proceed();
  }, [blocker, dirty, pending]);

  useEffect(() => {
    dirtyRef.current = dirty || pending;
    if (!dirty && !pending) return;
    function warn(event) {
      event.preventDefault();
      event.returnValue = '';
    }
    window.addEventListener('beforeunload', warn);
    return () => {
      dirtyRef.current = false;
      window.removeEventListener('beforeunload', warn);
    };
  }, [dirty, dirtyRef, pending]);

  useEffect(() => {
    const unsubscribe = session.listen(() => {
      if (session.scope() !== scope) saveRequest.current?.abort();
    });
    return () => {
      unsubscribe();
      saveRequest.current?.abort();
    };
  }, [scope]);

  function change(field, value) {
    setDraft((previous) => {
      const next = { ...previous };
      if (value === (profile[field] ?? '')) delete next[field];
      else next[field] = value;
      return next;
    });
    setErrors((previous) => ({ ...previous, [field]: '' }));
    setSaved(false);
  }

  function selectAvatar(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    const error =
      file.size > 5 * 1024 * 1024
        ? 'Choose an image up to 5 MiB.'
        : file.type && !avatarTypes.includes(file.type)
          ? 'Choose a JPEG, PNG or WebP image.'
          : '';
    setErrors((previous) => ({ ...previous, avatar: error }));
    setAvatar(error ? null : file);
    if (error) event.target.value = '';
    setSaved(false);
  }

  function close() {
    setEditing(false);
    setDraft({});
    setAvatar(null);
    setErrors({});
    setFailure('');
    setSaved(false);
    requestAnimationFrame(() => entry.current?.focus());
  }

  async function save(event) {
    event.preventDefault();
    if (!dirty || saveRequest.current || session.scope() !== scope) return;
    const controller = new AbortController();
    saveRequest.current = controller;
    setPending(true);
    setFailure('');
    setErrors({});
    const current = () =>
      !controller.signal.aborted && session.scope() === scope;
    try {
      let payload = draft;
      if (avatar) {
        payload = new FormData();
        for (const [field, value] of Object.entries(draft))
          payload.append(field, String(value));
        payload.append('avatar', avatar);
      }
      const updated = await authClient().request('me_partial_update', {
        payload,
        signal: controller.signal,
      });
      if (!current()) return;
      await cache.cancelQueries({ queryKey: ['account'], exact: true });
      if (avatar)
        await cache.cancelQueries({ queryKey: avatarKey, exact: true });
      if (!current()) return;
      cache.setQueryData(['account'], updated);
      void cache.invalidateQueries({ queryKey: socialKey(scope) });
      void cache.invalidateQueries({ queryKey: ['discovery'] });
      if (avatar) {
        cache.setQueryData(avatarKey, avatar);
        void cache.invalidateQueries({ queryKey: avatarKey, exact: true });
      }
      setDraft({});
      setAvatar(null);
      if (fileInput.current) fileInput.current.value = '';
      setSaved(true);
    } catch (error) {
      if (!current()) return;
      const details = {};
      if (error?.status === 400) {
        for (const field of [
          'first_name',
          'last_name',
          'biography',
          'private',
          'avatar',
        ]) {
          const messages = error.details?.[field];
          if (
            Array.isArray(messages) &&
            messages.every((item) => typeof item === 'string')
          )
            details[field] = messages.join(' ');
        }
      }
      setErrors(details);
      setFailure(
        Object.keys(details).length
          ? 'Review the highlighted fields and try again.'
          : error?.status === 429
            ? 'Too many changes. Wait a moment and try again.'
            : 'Could not save your profile. Your changes are still here.',
      );
    } finally {
      if (current()) setPending(false);
      saveRequest.current = null;
    }
  }

  if (!editing)
    return (
      <Action ref={entry} tone="outline" onClick={() => setEditing(true)}>
        Edit artist profile
      </Action>
    );

  const keepEditing = () => {
    if (blocker.state === 'blocked') blocker.reset();
    setDiscard(false);
  };
  return (
    <section className="profile-editor" aria-labelledby="profile-editor-title">
      <h2 id="profile-editor-title">Edit artist profile</h2>
      <form className="auth-form" onSubmit={save} aria-busy={pending}>
        <fieldset className="profile-editor-fields" disabled={pending}>
          <div className="profile-avatar-row">
            <AvatarPreview blob={avatar ?? image.data} />
            <Field
              ref={fileInput}
              label="Avatar"
              type="file"
              accept={avatarTypes.join(',')}
              onChange={selectAvatar}
              invalid={!!errors.avatar}
              help={errors.avatar || 'JPEG, PNG or WebP, up to 5 MiB.'}
            />
          </div>
          {fields.map(([name, label, autoComplete], index) => (
            <Field
              key={name}
              ref={index === 0 ? firstName : undefined}
              label={label}
              autoComplete={autoComplete}
              maxLength={150}
              value={draft[name] ?? profile[name] ?? ''}
              invalid={!!errors[name]}
              help={errors[name]}
              onChange={(event) => change(name, event.target.value)}
            />
          ))}
          <div className="field">
            <label htmlFor="artist-profile-bio">Bio</label>
            <textarea
              id="artist-profile-bio"
              rows={4}
              maxLength={2000}
              value={draft.biography ?? profile.biography ?? ''}
              onChange={(event) => change('biography', event.target.value)}
              aria-invalid={!!errors.biography}
              aria-describedby={
                errors.biography ? 'artist-profile-bio-error' : undefined
              }
            />
            {errors.biography && (
              <small id="artist-profile-bio-error" className="invalid">
                {errors.biography}
              </small>
            )}
          </div>
          <div className="field">
            <label htmlFor="artist-profile-visibility">
              Profile visibility
            </label>
            <select
              id="artist-profile-visibility"
              value={(draft.private ?? profile.private) ? 'private' : 'public'}
              onChange={(event) =>
                change('private', event.target.value === 'private')
              }
              aria-invalid={!!errors.private}
              aria-describedby="artist-profile-visibility-help"
            >
              <option value="public">Public</option>
              <option value="private">Private</option>
            </select>
            <small
              id="artist-profile-visibility-help"
              className={errors.private ? 'invalid' : undefined}
            >
              {errors.private || 'Controls who can see your artist profile.'}
            </small>
          </div>
        </fieldset>
        {failure && <p role="alert">{failure}</p>}
        {saved && <p role="status">Profile saved.</p>}
        <div className="profile-editor-actions">
          <Action type="submit" disabled={!dirty || pending}>
            {pending ? 'Saving…' : 'Save profile'}
          </Action>
          <Action
            tone="subtle"
            disabled={pending}
            onClick={() => (dirty ? setDiscard(true) : close())}
          >
            {dirty ? 'Cancel' : 'Close editor'}
          </Action>
        </div>
      </form>
      <SurfaceDialog
        visible={discard || blocker.state === 'blocked'}
        heading={pending ? 'Profile is saving' : 'Discard profile changes?'}
        dismiss={keepEditing}
      >
        <p>
          {pending
            ? 'Stay on this page while your changes are saved.'
            : 'Your unsaved changes will be lost.'}
        </p>
        <div className="profile-editor-actions">
          <Action tone="subtle" onClick={keepEditing}>
            {pending ? 'Stay on this page' : 'Keep editing'}
          </Action>
          {!pending && (
            <Action
              onClick={() => {
                setDiscard(false);
                if (blocker.state === 'blocked') blocker.proceed();
                else close();
              }}
            >
              Discard changes
            </Action>
          )}
        </div>
      </SurfaceDialog>
    </section>
  );
}
