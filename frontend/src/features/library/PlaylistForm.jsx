import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { Action } from '../../components/Action';
import { Field } from '../../components/Fields';
import { SurfaceDialog } from '../../components/SurfaceDialog';
import { message, refreshLibrary } from './data';

export function PlaylistForm({ playlist, dismiss, scope }) {
  const [title, setTitle] = useState(playlist?.title ?? '');
  const [description, setDescription] = useState(playlist?.description ?? '');
  const [visibility, setVisibility] = useState(
    playlist?.visibility ?? 'private',
  );
  const [discard, setDiscard] = useState(false);
  const [artwork, setArtwork] = useState(null);
  const [artworkError, setArtworkError] = useState('');
  const cache = useQueryClient();
  const navigate = useNavigate();
  const dirty =
    !!artwork ||
    title !== (playlist?.title ?? '') ||
    description !== (playlist?.description ?? '') ||
    visibility !== (playlist?.visibility ?? 'private');
  const mutation = useMutation({
    mutationFn: () => {
      if (session.scope() !== scope) throw new Error('Session changed.');
      const payload = playlist
        ? {
            ...(title !== playlist.title ? { title: title.trim() } : {}),
            ...(description !== playlist.description ? { description } : {}),
            ...(visibility !== playlist.visibility ? { visibility } : {}),
          }
        : { title: title.trim(), description, visibility };
      return authClient().request(
        playlist ? 'playlists_partial_update' : 'playlists_create',
        {
          parameters: playlist ? { id: playlist.id } : {},
          payload: artwork
            ? (() => {
                const form = new FormData();
                Object.entries(payload).forEach(([key, value]) =>
                  form.append(key, value),
                );
                form.append('artwork', artwork);
                return form;
              })()
            : payload,
        },
      );
    },
    onSuccess: async (value) => {
      if (session.scope() !== scope) return;
      await refreshLibrary(cache, scope);
      if (session.scope() !== scope) return;
      dismiss();
      if (!playlist) navigate(`/playlists/${value.id}`);
    },
  });
  return (
    <SurfaceDialog
      heading={playlist ? 'Edit playlist' : 'Create playlist'}
      visible
      dismiss={() => {
        if (!mutation.isPending) {
          if (dirty) setDiscard(true);
          else dismiss();
        }
      }}
    >
      <form
        className="library-form"
        onSubmit={(event) => {
          event.preventDefault();
          if (title.trim() && !mutation.isPending) mutation.mutate();
        }}
      >
        <Field
          label="Title"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          required
          maxLength={200}
        />
        <label className="column">
          Description
          <textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            maxLength={10000}
            rows={4}
          />
        </label>
        <label className="column">
          Visibility
          <select
            value={visibility}
            onChange={(event) => setVisibility(event.target.value)}
          >
            <option value="private">Private</option>
            <option value="public">Public</option>
          </select>
        </label>
        <label className="column">
          Artwork (optional)
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (
                file &&
                (file.size > 5 * 1024 * 1024 ||
                  !['image/jpeg', 'image/png', 'image/webp'].includes(
                    file.type,
                  ))
              ) {
                setArtwork(null);
                setArtworkError('Choose a JPEG, PNG or WebP image up to 5 MB.');
              } else {
                setArtwork(file ?? null);
                setArtworkError('');
              }
            }}
          />
        </label>
        {artworkError && <p role="alert">{artworkError}</p>}
        <p className="library-caption">
          Private playlists are visible to you and existing editors. Public
          playlists never grant access to private tracks.
        </p>
        {mutation.isError && <p role="alert">{message(mutation.error)}</p>}
        <Action
          type="submit"
          disabled={
            !!artworkError ||
            !title.trim() ||
            mutation.isPending ||
            (!!playlist && !dirty)
          }
        >
          {mutation.isPending
            ? 'Saving…'
            : playlist
              ? 'Save changes'
              : 'Create playlist'}
        </Action>
        {discard && (
          <div role="alert">
            <p>Discard your unsaved changes?</p>
            <Action tone="outline" onClick={dismiss}>
              Discard changes
            </Action>
            <Action tone="subtle" onClick={() => setDiscard(false)}>
              Keep editing
            </Action>
          </div>
        )}
      </form>
    </SurfaceDialog>
  );
}
