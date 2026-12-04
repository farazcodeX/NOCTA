import { Collaboration } from './Collaboration';
import { ReportAction } from '../safety/ReportAction';
import { PlaylistArtwork } from './PlaylistArtwork';
import { useEffect, useRef, useState } from 'react';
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
  libraryCollectionKey,
  message,
  playlistKey,
  refreshLibrary,
  useLibraryCollection,
  usePlaylist,
} from './data';
const moveItem = 'playlists_items_partial_update';
const removeItem = 'playlists_items_destroy';

function itemError(error) {
  if (error?.status === 409)
    return 'This playlist changed elsewhere. Review the track order before trying again.';
  if (
    error?.status === 400 &&
    (error.details?.tracks?.includes?.('One or more tracks are unavailable') ||
      error.details?.track?.includes?.('Track is not in playlist') ||
      error.details?.position?.includes?.(
        'Existing track and position required',
      ))
  )
    return 'This track is no longer available to edit in this playlist.';
  return message(error);
}

function Item({
  item,
  index,
  position,
  count,
  canEdit,
  pending,
  orderMatches,
  move,
  confirmRemoval,
  scope,
}) {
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
      {canEdit && position !== undefined && (
        <>
          {[-1, 1].map((step) => {
            const direction = step < 0 ? 'up' : 'down';
            const destination = position + step;
            const disabled =
              pending ||
              !orderMatches ||
              destination < 0 ||
              destination >= count;
            return (
              <Action
                key={direction}
                tone="subtle"
                className="playlist-item-control"
                aria-label={`Move ${item.title} ${direction}`}
                aria-disabled={disabled || undefined}
                onClick={(event) => {
                  if (!disabled) move(item, destination, event.currentTarget);
                }}
              >
                {step < 0 ? '↑' : '↓'}
              </Action>
            );
          })}
          <Action
            tone="subtle"
            className="playlist-item-control"
            aria-label={`Remove ${item.title} from playlist`}
            aria-haspopup="dialog"
            aria-disabled={pending || undefined}
            onClick={() => {
              if (!pending) confirmRemoval(item);
            }}
          >
            Remove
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
  const playlist = detail.data;
  const canEditItems = viewer.signedIn && playlist?.can_edit_items === true;
  const order = playlist?.tracks;
  const orderMatches =
    !!(order && items.data) &&
    items.data.pages.every((page) => page.count === order.length) &&
    items.items.every(
      ({ track, position }, index) =>
        position === index && track === order[index],
    ) &&
    (items.hasNextPage || items.items.length === order.length);
  const orderStale = canEditItems && !!items.data && !orderMatches;
  const revision = playlist?.revision;
  const { refetch: refetchItems } = items;
  const navigate = useNavigate();
  const location = useLocation();
  const player = usePlayer();
  const [edit, setEdit] = useState(false);
  const [remove, setRemove] = useState(false);
  const [addingTracks, setAddingTracks] = useState(false);
  const [removingTrack, setRemovingTrack] = useState(null);
  const tracksHeading = useRef(null);
  const moveControl = useRef(null);
  const refreshFocus = useRef(null);
  const editingItem = useRef(false);
  const [playing, setPlaying] = useState(false);
  const [playError, setPlayError] = useState('');
  useEffect(() => {
    // The detail poll can advance independently of the paginated item query.
    // Replace any earlier item request and keep its last rows visible while loading.
    if (!orderStale) return;
    if (document.activeElement?.matches('.playlist-item-control'))
      refreshFocus.current = document.activeElement;
    void refetchItems();
  }, [orderStale, revision, refetchItems]);
  useEffect(() => {
    if (!orderMatches || !refreshFocus.current) return;
    const control = refreshFocus.current;
    refreshFocus.current = null;
    if (document.activeElement === document.body) {
      const target = control.isConnected ? control : tracksHeading.current;
      target?.focus({ preventScroll: true });
    }
  }, [orderMatches]);
  const mutation = useMutation({
    retry: false,
    mutationFn: ({ playlist, operation, track, position }) =>
      editItem({
        cache,
        scope: viewer.scope,
        playlist,
        operation,
        track,
        position,
      }),
    onSuccess: (_, { operation }) => {
      if (operation === removeItem) setRemovingTrack(null);
    },
    onSettled: () => {
      editingItem.current = false;
    },
  });
  const completed = mutation.isSuccess ? mutation.variables : null;
  useEffect(() => {
    if (!completed) return;
    if (completed.operation === removeItem) {
      tracksHeading.current?.focus();
    } else if (document.activeElement === document.body) {
      const target = moveControl.current?.isConnected
        ? moveControl.current
        : tracksHeading.current;
      target?.focus({ preventScroll: true });
    }
  }, [completed]);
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
  const owner = viewer.signedIn && account.data?.id === playlist.owner;
  const positions = new Map(
    playlist.tracks.map((track, index) => [track, index]),
  );
  const itemPending =
    mutation.isPending || detail.isFetching || items.isFetching;
  const confirmingRemoval = canEditItems && removingTrack !== null;

  function submitItem(item, operation, position) {
    if (
      !canEditItems ||
      itemPending ||
      editingItem.current ||
      !positions.has(item.track) ||
      (operation === moveItem &&
        (!orderMatches ||
          cache.getQueryData(playlistKey(viewer.scope, id)) !== playlist ||
          cache.getQueryData(
            libraryCollectionKey(viewer.scope, 'playlists_items_list', id),
          ) !== items.data))
    )
      return;
    editingItem.current = true;
    mutation.mutate({
      playlist,
      track: item.track,
      title: item.title,
      operation,
      position,
    });
  }

  function dismissRemoval() {
    if (editingItem.current) return;
    mutation.reset();
    setRemovingTrack(null);
  }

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
      <section
        className="content-section"
        aria-labelledby="playlist-tracks"
        onFocus={(event) => {
          if (orderStale)
            refreshFocus.current = event.target.matches(
              '.playlist-item-control',
            )
              ? event.target
              : null;
        }}
      >
        <div className="section-heading">
          <h2 id="playlist-tracks" ref={tracksHeading} tabIndex={-1}>
            Tracks
          </h2>
          {canEditItems && (
            <Action
              tone="outline"
              aria-haspopup="dialog"
              disabled={mutation.isPending}
              onClick={() => {
                if (!editingItem.current) setAddingTracks(true);
              }}
            >
              Add tracks
            </Action>
          )}
        </div>
        <p className="playlist-item-feedback" role="status">
          {!confirmingRemoval && mutation.isPending
            ? `Moving ${mutation.variables.title}…`
            : orderStale
              ? items.isFetching
                ? 'Playlist order changed elsewhere. Refreshing tracks…'
                : 'Track order is out of date. Refresh tracks to move them.'
              : completed?.operation === moveItem
                ? `${completed.title} moved to position ${completed.position + 1}.`
                : completed
                  ? `${completed.title} removed from playlist.`
                  : ''}
        </p>
        {orderStale && !items.isFetching && !items.isError && (
          <Action
            tone="outline"
            onClick={() => void Promise.all([detail.refetch(), refetchItems()])}
          >
            Refresh tracks
          </Action>
        )}
        {!confirmingRemoval && mutation.isError && (
          <p role="alert">{itemError(mutation.error)}</p>
        )}
        <CollectionState result={items} label="Tracks">
          <ol className="library-tracks">
            {items.items.map((item, index) => (
              <Item
                key={item.id}
                item={item}
                index={index}
                position={positions.get(item.track)}
                count={playlist.tracks.length}
                canEdit={canEditItems}
                pending={itemPending}
                orderMatches={orderMatches}
                move={(track, position, control) => {
                  moveControl.current = control;
                  submitItem(track, moveItem, position);
                }}
                confirmRemoval={(track) => {
                  if (editingItem.current) return;
                  mutation.reset();
                  setRemovingTrack(track);
                }}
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
      {confirmingRemoval && (
        <SurfaceDialog
          heading="Remove track from playlist?"
          visible
          dismiss={dismissRemoval}
        >
          <p className="playlist-remove-description">
            Remove “{removingTrack.title}” from “{playlist.title}”? The track
            stays in the catalog.
          </p>
          {mutation.isError && <p role="alert">{itemError(mutation.error)}</p>}
          {mutation.isPending && <p role="status">Removing track…</p>}
          <div className="library-toolbar">
            <Action
              tone="outline"
              disabled={mutation.isPending}
              onClick={dismissRemoval}
            >
              Cancel
            </Action>
            <Action
              tone="danger"
              disabled={itemPending || !positions.has(removingTrack.track)}
              onClick={() => submitItem(removingTrack, removeItem)}
            >
              Remove track
            </Action>
          </div>
        </SurfaceDialog>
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
