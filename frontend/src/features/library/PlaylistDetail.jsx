import { Collaboration } from './Collaboration';
import { ReportAction } from '../safety/ReportAction';
import { PlaylistArtwork } from './PlaylistArtwork';
import { useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useAccount } from '../../authentication/useAccount';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { useTrack, useViewer, validId } from '../track/data';
import { Action } from '../../components/Action';
import { BlankState, Placeholder } from '../../components/Notice';
import { SurfaceDialog } from '../../components/SurfaceDialog';
import { artworkStyle, CollectionState } from '../discovery/Collection';
import { usePlayer } from '../playback/Player';
import { LibraryTrack } from './LibraryTrack';
import { PlaylistForm } from './PlaylistForm';
import { PlaylistTrackPicker } from './PlaylistTrackPicker';
import {
  editItem,
  message,
  refreshLibrary,
  useLibraryCollection,
  usePlaylist,
} from './data';
function Item({ item, index, count, owner, pending, mutate, scope }) {
  const track = useTrack(item.track, scope);
  if (track.isPending)
    return (
      <li>
        <Placeholder label={`Loading ${item.title}`} />
      </li>
    );
  if (track.isError)
    return (
      <li>
        <BlankState
          heading="Track unavailable"
          error
          onRetry={() => track.refetch()}
        >
          This track may have changed or become private.
        </BlankState>
      </li>
    );
  return (
    <LibraryTrack track={track.data} index={index}>
      {owner && (
        <>
          <Action
            tone="subtle"
            aria-label={`Move ${item.title} up`}
            disabled={pending || index === 0}
            onClick={() =>
              mutate({
                operation: 'playlists_items_partial_update',
                track: item.track,
                position: item.position - 1,
              })
            }
          >
            ↑
          </Action>
          <Action
            tone="subtle"
            aria-label={`Move ${item.title} down`}
            disabled={pending || index === count - 1}
            onClick={() =>
              mutate({
                operation: 'playlists_items_partial_update',
                track: item.track,
                position: item.position + 1,
              })
            }
          >
            ↓
          </Action>
          <Action
            tone="subtle"
            disabled={pending}
            onClick={() =>
              mutate({
                operation: 'playlists_items_destroy',
                track: item.track,
              })
            }
          >
            Remove
            <span className="visually-hidden"> {item.title} from playlist</span>
          </Action>
        </>
      )}
    </LibraryTrack>
  );
}
function PlaylistContents({ id, viewer }) {
  const account = useAccount();
  const detail = usePlaylist(id, viewer.scope, account.data?.id);
  const items = useLibraryCollection(
    'playlists_items_list',
    viewer.scope,
    validId(id),
    id,
  );
  const cache = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  const player = usePlayer();
  const [edit, setEdit] = useState(false);
  const [remove, setRemove] = useState(false);
  const [addingTracks, setAddingTracks] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [playError, setPlayError] = useState('');
  const mutation = useMutation({
    mutationFn: (action) =>
      editItem({
        cache,
        scope: viewer.scope,
        playlist: detail.data,
        ...action,
      }),
  });
  const deletion = useMutation({
    mutationFn: () =>
      authClient().request('playlists_destroy', { parameters: { id } }),
    onSuccess: async () => {
      if (session.scope() !== viewer.scope) return;
      await refreshLibrary(cache, viewer.scope);
      if (session.scope() !== viewer.scope) return;
      navigate('/library', { replace: true });
    },
  });
  if (!validId(id))
    return (
      <BlankState heading="Playlist unavailable">
        Check the playlist link.
      </BlankState>
    );
  if (detail.isPending)
    return <Placeholder label="Loading playlist" kind="card" />;
  if (detail.isError || [403, 404].includes(items.error?.status))
    return (
      <BlankState
        error
        heading="Playlist unavailable"
        onRetry={() => Promise.all([detail.refetch(), items.refetch()])}
      >
        It may be private, deleted, or temporarily unavailable.
      </BlankState>
    );
  const playlist = detail.data;
  const owner = viewer.signedIn && account.data?.id === playlist.owner;
  const canEditItems = viewer.signedIn && playlist.can_edit_items === true;
  async function playPlaylist() {
    setPlaying(true);
    setPlayError('');
    try {
      const tracks = [];
      const current = owner
        ? playlist
        : (await detail.refetch({ throwOnError: true })).data;
      if (session.scope() !== viewer.scope) return;
      for (const trackId of current.tracks.slice(0, 100)) {
        const track = await authClient().request('tracks_retrieve', {
          parameters: { id: trackId },
        });
        if (session.scope() !== viewer.scope) return;
        tracks.push(track);
      }
      if (tracks.length && player) {
        player.clear();
        tracks.forEach((track) => player.enqueue(track));
        await player.play(tracks[0]);
      }
    } catch {
      setPlayError(
        'Playback could not start. Refresh this playlist and try again.',
      );
    } finally {
      setPlaying(false);
    }
  }
  return (
    <div className="library-page">
      <Link
        className="discovery-link"
        to={location.state?.sharedLibrary ? '/library?view=shared' : '/library'}
      >
        Back to Library
      </Link>
      <header
        className="playlist-hero catalog-atmosphere"
        style={artworkStyle(
          playlist.visibility === 'public' && playlist.artwork_url,
        )}
      >
        <PlaylistArtwork playlist={playlist} />
        <div>
          <p className="library-caption">
            {playlist.visibility} playlist ·{' '}
            {owner
              ? 'Your playlist'
              : playlist.can_edit_items
                ? 'Shared with you · Editor'
                : 'Public collection'}
          </p>
          <h1>{playlist.title}</h1>
          {playlist.description && (
            <p className="playlist-description">{playlist.description}</p>
          )}
          <p className="library-caption">
            Owner: {owner ? account.data.username : playlist.owner}
          </p>
          <div className="library-toolbar">
            {playlist.visibility === 'public' && (
              <ReportAction
                kind="playlist"
                id={playlist.id}
                title={playlist.title}
              />
            )}
            <Action
              disabled={!player || !playlist.tracks.length || playing}
              onClick={playPlaylist}
            >
              {playing
                ? 'Preparing…'
                : playlist.tracks.length > 100
                  ? 'Play first 100 tracks'
                  : 'Play playlist'}
            </Action>
            {owner && (
              <>
                <Collaboration playlist={playlist} scope={viewer.scope} />
                <Action tone="outline" onClick={() => setEdit(true)}>
                  Edit playlist
                </Action>
                <Action tone="subtle" onClick={() => setRemove(true)}>
                  Delete playlist
                </Action>
              </>
            )}
          </div>
        </div>
      </header>
      {playError && <p role="alert">{playError}</p>}
      {mutation.isError && <p role="alert">{message(mutation.error)}</p>}
      {mutation.isSuccess && <p role="status">Playlist updated.</p>}
      <section className="content-section" aria-labelledby="playlist-tracks">
        <div className="section-heading">
          <h2 id="playlist-tracks">Tracks</h2>
          {canEditItems && (
            <Action
              tone="outline"
              aria-haspopup="dialog"
              onClick={() => setAddingTracks(true)}
            >
              Add tracks
            </Action>
          )}
        </div>
        <CollectionState result={items} label="Tracks">
          <ol className="library-tracks">
            {items.items.map((item, index) => (
              <Item
                key={item.id}
                item={item}
                index={index}
                count={items.data.pages[0].count}
                owner={playlist.can_edit_items === true}
                pending={
                  mutation.isPending || detail.isFetching || items.isFetching
                }
                mutate={mutation.mutate}
                scope={viewer.scope}
              />
            ))}
          </ol>
        </CollectionState>
      </section>
      {canEditItems && (
        <PlaylistTrackPicker
          playlist={playlist}
          scope={viewer.scope}
          visible={addingTracks}
          dismiss={() => setAddingTracks(false)}
        />
      )}
      {edit && (
        <PlaylistForm
          playlist={playlist}
          scope={viewer.scope}
          dismiss={() => setEdit(false)}
        />
      )}
      {remove && (
        <SurfaceDialog
          heading="Delete playlist?"
          visible
          dismiss={deletion.isPending ? () => {} : () => setRemove(false)}
        >
          <p>
            Delete “{playlist.title}” from your library? Its tracks remain
            available independently.
          </p>
          {deletion.isError && <p role="alert">{message(deletion.error)}</p>}
          <div className="library-toolbar">
            <Action
              tone="outline"
              disabled={deletion.isPending}
              onClick={() => setRemove(false)}
            >
              Cancel
            </Action>
            <Action
              disabled={deletion.isPending}
              onClick={() => deletion.mutate()}
            >
              {deletion.isPending ? 'Deleting…' : 'Delete playlist'}
            </Action>
          </div>
        </SurfaceDialog>
      )}
    </div>
  );
}
export default function PlaylistDetail() {
  const { playlistId } = useParams();
  const viewer = useViewer();
  return (
    <PlaylistContents
      key={`${playlistId}:${viewer.scope}`}
      id={playlistId}
      viewer={viewer}
    />
  );
}
