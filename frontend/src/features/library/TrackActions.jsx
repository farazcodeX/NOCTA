import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Action } from '../../components/Action';
import { SurfaceDialog } from '../../components/SurfaceDialog';
import { CollectionState } from '../discovery/Collection';
import { useTrack, useViewer } from '../track/data';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import {
  editItem,
  message,
  refreshLibrary,
  useLibraryCollection,
} from './data';

export function LikeTrack({ track }) {
  const viewer = useViewer();
  const cache = useQueryClient();
  const detail = useTrack(track.id, viewer.scope);
  const current = detail.data ?? track;
  const liked = current.social?.liked;
  const mutation = useMutation({
    mutationFn: () =>
      authClient().request(
        liked ? 'tracks_like_destroy' : 'tracks_like_update',
        { parameters: { id: track.id } },
      ),
    onSettled: () => refreshLibrary(cache, viewer.scope),
  });
  if (!viewer.signedIn) return null;
  return (
    <div className="library-like">
      <Action
        tone="subtle"
        aria-pressed={liked === true}
        disabled={
          mutation.isPending || detail.isFetching || typeof liked !== 'boolean'
        }
        onClick={() => mutation.mutate()}
      >
        {liked ? 'Unlike' : 'Like'}
        <span className="visually-hidden"> {track.title}</span>
      </Action>
      {mutation.isError && <p role="alert">{message(mutation.error)}</p>}
    </div>
  );
}
function PlaylistPicker({ track, dismiss, scope }) {
  const cache = useQueryClient();
  const playlists = useLibraryCollection('playlists_list', scope);
  const mutation = useMutation({
    mutationFn: async (id) => {
      const playlist = await authClient().request('playlists_retrieve', {
        parameters: { id },
      });
      if (playlist.tracks.includes(track.id))
        throw new Error('This track is already in this playlist.');
      return editItem({
        cache,
        scope,
        playlist,
        track: track.id,
        operation: 'playlists_items_create',
      });
    },
  });
  return (
    <SurfaceDialog
      heading="Add to playlist"
      visible
      dismiss={mutation.isPending ? () => {} : dismiss}
    >
      <p>Choose a playlist for “{track.title}”.</p>
      <CollectionState
        result={{
          ...playlists,
          items: playlists.items.filter((playlist) => playlist.can_edit_items),
        }}
        label="Playlists"
      >
        <ul className="playlist-picker">
          {playlists.items
            .filter((playlist) => playlist.can_edit_items)
            .map((playlist) => (
              <li key={playlist.id}>
                <Action
                  tone="outline"
                  disabled={
                    mutation.isPending ||
                    mutation.isSuccess ||
                    playlist.tracks.includes(track.id)
                  }
                  onClick={() => mutation.mutate(playlist.id)}
                >
                  {playlist.title}
                  {playlist.tracks.includes(track.id) ? ' · Already added' : ''}
                </Action>
              </li>
            ))}
        </ul>
      </CollectionState>
      {mutation.isError && (
        <p role="alert">
          {mutation.error.status
            ? message(mutation.error)
            : mutation.error.message}
        </p>
      )}
      {mutation.isSuccess && <p role="status">Added to playlist.</p>}
      <Link to="/library" onClick={dismiss}>
        Manage your playlists
      </Link>
    </SurfaceDialog>
  );
}
export function AddToPlaylist({ track }) {
  const viewer = useViewer();
  const [open, setOpen] = useState(false);
  if (!viewer.signedIn) return null;
  return (
    <>
      <Action
        tone="subtle"
        aria-label={`Add to playlist: ${track.title}`}
        onClick={() => setOpen(true)}
      >
        Add to playlist<span className="visually-hidden">: {track.title}</span>
      </Action>
      {open && (
        <PlaylistPicker
          key={session.scope()}
          scope={viewer.scope}
          track={track}
          dismiss={() => setOpen(false)}
        />
      )}
    </>
  );
}
