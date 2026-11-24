import { useRef, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { Action } from '../../components/Action';
import { Field } from '../../components/Fields';
import { SurfaceDialog } from '../../components/SurfaceDialog';
import { Cover } from '../../components/Media';
import { CollectionState } from '../discovery/Collection';
import { validUsername } from '../social/data';
import { validId } from '../track/data';
import { libraryKey, message, useLibraryCollection } from './data';

function AccessSheet({ playlist, scope, roster, dismiss }) {
  const [input, setInput] = useState('');
  const cache = useQueryClient();
  const lock = useRef(false);
  const change = useMutation({
    mutationFn: async ({ member }) => {
      const value = input.trim();
      let id = member?.id ?? value;
      if (!member && !validId(value)) {
        if (!validUsername(value))
          throw new Error('Enter a valid username or account ID.');
        try {
          const profile = await authClient().request('users_retrieve', {
            parameters: { username: value },
          });
          id = profile.id;
        } catch (error) {
          if (error.status === 404)
            throw new Error(
              'No public profile found. Check the username or use a known account ID.',
            );
          throw error;
        }
      }
      if (scope !== session.scope()) throw new Error('Account changed.');
      if (id === playlist.owner)
        throw new Error('You already own this playlist.');
      if (!member && roster.items.some((entry) => entry.id === id))
        return 'This person already has access.';
      await authClient().request(
        member
          ? 'playlists_collaborators_destroy'
          : 'playlists_collaborators_update',
        {
          parameters: { id: playlist.id },
          payload: { user: id },
        },
      );
      return member ? 'Editor access removed.' : 'Editor access confirmed.';
    },
    onSuccess: async () => {
      if (session.scope() !== scope) return;
      setInput('');
      await cache.invalidateQueries({ queryKey: libraryKey(scope) });
    },
  });
  async function submit(member) {
    if (lock.current || scope !== session.scope()) return;
    lock.current = true;
    try {
      await change.mutateAsync({ member });
    } catch {
      /* The mutation renders feedback in the sheet. */
    } finally {
      lock.current = false;
    }
  }
  return (
    <SurfaceDialog
      visible
      placement="bottom"
      heading="Manage collaboration"
      dismiss={change.isPending ? () => {} : dismiss}
    >
      <div className="collaboration-sheet">
        <h3>{playlist.title}</h3>
        <p className="library-caption">
          Editors can add, remove and reorder tracks. Only you can manage
          access.
        </p>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
        >
          <Field
            label="Username or account ID"
            required
            maxLength={150}
            value={input}
            disabled={change.isPending}
            onChange={(event) => {
              setInput(event.target.value);
              change.reset();
            }}
          />
          <Action
            type="submit"
            disabled={
              !input.trim() ||
              change.isPending ||
              roster.isError ||
              roster.isPending
            }
          >
            Grant access
          </Action>
        </form>
        <div aria-live="polite">{change.isSuccess && change.data}</div>
        {change.isError && (
          <p role="alert">
            {change.error.status
              ? change.error.status === 400
                ? 'Choose another active account.'
                : message(change.error)
              : change.error.message}
          </p>
        )}
        <h3>Editors</h3>
        {!roster.isPending && !roster.isError && !roster.items.length ? (
          <p className="library-caption">Only you can edit this playlist.</p>
        ) : (
          <CollectionState
            label="Editors"
            result={{ ...roster, items: roster.isError ? [] : roster.items }}
          >
            <ul className="collaboration-members">
              {roster.items.map((member) => (
                <li key={member.id}>
                  <Cover round fallback="person" />
                  <span>{member.username || member.id}</span>
                  <Action
                    tone="outline"
                    aria-label={`Remove access for ${member.username || member.id}`}
                    disabled={change.isPending}
                    onClick={() => submit(member)}
                  >
                    Remove access
                  </Action>
                </li>
              ))}
            </ul>
          </CollectionState>
        )}
      </div>
    </SurfaceDialog>
  );
}

export function Collaboration({ playlist, scope }) {
  const [open, setOpen] = useState(false);
  const roster = useLibraryCollection(
    'playlists_collaborators_list',
    scope,
    true,
    playlist.id,
  );
  return (
    <>
      <Action tone="outline" onClick={() => setOpen(true)}>
        {roster.items.length || roster.isError
          ? 'Manage collaboration'
          : 'Collaborate…'}
      </Action>
      {open && (
        <AccessSheet
          playlist={playlist}
          scope={scope}
          roster={roster}
          dismiss={() => setOpen(false)}
        />
      )}
    </>
  );
}
