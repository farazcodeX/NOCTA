import { useId, useRef } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { Action } from '../../components/Action';
import { Placeholder } from '../../components/Notice';
import { useViewer } from '../track/data';

const categories = [
  [
    'social',
    'Social activity',
    'New followers, and likes, reposts and comments on your tracks.',
  ],
  [
    'music',
    'New music',
    'Tracks and playlists published by people you follow.',
  ],
];

function PreferenceRow({ title, description, value, saving, onChange }) {
  const id = useId();
  return (
    <li className="preference-row">
      <div>
        <h3 id={id}>{title}</h3>
        <p id={`${id}-description`}>{description}</p>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={value}
        aria-labelledby={id}
        aria-describedby={`${id}-description`}
        aria-disabled={saving}
        className="material-toggle"
        onClick={onChange}
      >
        <span className="material-toggle-thumb" aria-hidden="true" />
      </button>
    </li>
  );
}

function Preferences({ scope }) {
  const cache = useQueryClient();
  const key = ['notification-preferences', scope];
  const saving = useRef(false);
  const prefs = useQuery({
    queryKey: key,
    queryFn: ({ signal }) =>
      authClient().request('me_notification_preferences_retrieve', { signal }),
  });
  const update = useMutation({
    mutationFn: (payload) =>
      authClient().request('me_notification_preferences_partial_update', {
        payload,
      }),
    onSuccess: (value) => {
      if (scope === session.scope()) cache.setQueryData(key, value);
    },
    onError: () => {
      if (scope === session.scope())
        return cache.invalidateQueries({ queryKey: key, exact: true });
    },
  });
  async function change(category, enabled) {
    if (saving.current || scope !== session.scope()) return;
    saving.current = true;
    try {
      await cache.cancelQueries({ queryKey: key, exact: true });
      if (scope === session.scope())
        await update.mutateAsync({ [category]: enabled });
    } catch {
      // The mutation renders feedback and checks the saved value.
    } finally {
      saving.current = false;
    }
  }

  const available = categories.filter(
    ([category]) => typeof prefs.data?.[category] === 'boolean',
  );
  return (
    <section
      className="notification-preferences"
      aria-labelledby="notification-preference-heading"
    >
      <h2 id="notification-preference-heading">Notification preferences</h2>
      <p>Choose which new in-app notifications you receive.</p>
      {prefs.isPending ? (
        <div className="preferences-loading">
          <Placeholder label="Loading notification preferences" />
        </div>
      ) : prefs.isError ? (
        <div className="preferences-loading">
          <p role="alert">Couldn’t load notification preferences.</p>
          <Action
            tone="outline"
            disabled={prefs.isFetching}
            onClick={() => prefs.refetch()}
          >
            Try again
          </Action>
        </div>
      ) : available.length ? (
        <ul>
          {available.map(([category, title, description]) => (
            <PreferenceRow
              key={category}
              title={title}
              description={description}
              value={prefs.data[category]}
              saving={update.isPending}
              onChange={() => change(category, !prefs.data[category])}
            />
          ))}
        </ul>
      ) : (
        <p>No notification preferences are available.</p>
      )}
      <p role="status">
        {update.isPending
          ? 'Saving…'
          : update.isSuccess
            ? 'Preference saved.'
            : ''}
      </p>
      {update.isError && (
        <p role="alert">
          The change couldn’t be confirmed. Check the setting and try again.
        </p>
      )}
    </section>
  );
}

export function NotificationPreferences() {
  const viewer = useViewer();
  return (
    viewer.signedIn && <Preferences key={viewer.scope} scope={viewer.scope} />
  );
}
