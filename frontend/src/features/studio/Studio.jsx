import {
  Link,
  NavLink,
  Outlet,
  useOutletContext,
  useSearchParams,
} from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { useEffect } from 'react';
import { authClient } from '../../authentication/client';
import { useViewer, dateLabel } from '../track/data';
import { Action } from '../../components/Action';
import { StudioArtwork } from './StudioArtwork';
import { CollectionState } from '../discovery/Collection';
import { PlayTrack } from '../playback/Controls';
import {
  activeRestriction,
  bytes,
  studioKey,
  useStudioCollection,
} from './data';
import '../../styles/studio.css';
export const useStudio = () => useOutletContext();
export function StudioFrame() {
  const account = useOutletContext();
  const viewer = useViewer();
  const settings = useQuery({
    queryKey: [...studioKey(viewer.scope), 'settings'],
    staleTime: Infinity,
    retry: false,
    queryFn: ({ signal }) =>
      authClient().request('me_upload_settings_retrieve', { signal }),
  });
  const restrictions = useStudioCollection(
    viewer.scope,
    'me_restrictions_list',
  );
  const content = useStudioCollection(
    viewer.scope,
    'me_content_restrictions_list',
  );
  useEffect(() => {
    if (restrictions.hasNextPage && !restrictions.isFetching)
      void restrictions.fetchNextPage();
  }, [restrictions]);
  useEffect(() => {
    if (content.hasNextPage && !content.isFetching)
      void content.fetchNextPage();
  }, [content]);
  const checked =
    !restrictions.isPending &&
    !content.isPending &&
    !restrictions.hasNextPage &&
    !content.hasNextPage &&
    !restrictions.isError &&
    !content.isError;
  const canUpload =
    checked &&
    account.verified &&
    !activeRestriction(restrictions.items, 'upload');
  const canEdit =
    checked && !activeRestriction(restrictions.items, 'interaction');
  const canCreate = canUpload && canEdit;
  const canPublish =
    checked &&
    account.verified &&
    canEdit &&
    !activeRestriction(restrictions.items, 'publish');
  return (
    <div className="studio-page">
      <nav className="studio-nav" aria-label="Creator Studio">
        <NavLink to="/studio" end>
          Overview
        </NavLink>
        <NavLink to="/studio/tracks" end>
          My tracks
        </NavLink>
        <NavLink to="/studio/new">Upload a track</NavLink>
      </nav>
      {!account.verified && (
        <p className="studio-notice">
          Verify your email to create, upload or publish tracks.{' '}
          <Link to="/auth/verify">Verify email</Link>
        </p>
      )}
      {!checked && (
        <p role={restrictions.isError || content.isError ? 'alert' : 'status'}>
          Creator permissions{' '}
          {restrictions.isError || content.isError
            ? 'could not be checked. Reload before making changes.'
            : 'are being checked…'}
        </p>
      )}
      {checked && account.verified && !canUpload && (
        <p role="alert">
          Uploads are currently restricted for this account. Existing ready
          audio remains available where permitted.
        </p>
      )}
      {checked && !canEdit && (
        <p role="alert">
          Track creation, metadata and publication changes are currently
          restricted.
        </p>
      )}
      {(!checked || !canUpload || !canPublish || !canEdit) && (
        <Action
          tone="outline"
          disabled={restrictions.isFetching || content.isFetching}
          onClick={() => {
            void restrictions.refetch();
            void content.refetch();
          }}
        >
          Refresh creator access
        </Action>
      )}
      <Outlet
        context={{
          account,
          viewer,
          settings: settings.data,
          settingsResult: settings,
          canUpload,
          canPublish,
          canEdit,
          canCreate,
          checked,
          content: content.items,
        }}
      />
    </div>
  );
}
function TrackRow({ track }) {
  const names = (track.artist_details || []).map((a) => a.name).join(', ');
  return (
    <li className="studio-track">
      <StudioArtwork track={track} />
      <div className="studio-track-copy">
        <Link className="studio-track-title" to={`/studio/tracks/${track.id}`}>
          {track.title}
        </Link>
        {names && <p>{names}</p>}
        <p className="muted">
          {track.status} · {track.visibility} ·{' '}
          {track.audio_state ? `Audio ${track.audio_state}` : 'No active audio'}
          {Number.isFinite(track.duration)
            ? ` · ${Math.floor(track.duration / 60)}:${String(Math.floor(track.duration % 60)).padStart(2, '0')}`
            : ''}
        </p>
        <time dateTime={track.updated_at}>{dateLabel(track.updated_at)}</time>
      </div>
      <div className="row">
        {track.audio_state === 'ready' && <PlayTrack track={track} />}
        <Link
          className="action action-outline"
          to={`/studio/tracks/${track.id}`}
        >
          Manage<span className="visually-hidden"> {track.title}</span>
        </Link>
      </div>
    </li>
  );
}
export function StudioTracks({ overview = false }) {
  const { viewer, account, canCreate } = useStudio();
  const [params, setParams] = useSearchParams();
  const status = ['draft', 'published'].includes(params.get('status'))
    ? params.get('status')
    : '';
  const audio = ['queued', 'processing', 'ready', 'failed'].includes(
    params.get('audio'),
  )
    ? params.get('audio')
    : '';
  const query = overview
    ? {}
    : {
        ...(status ? { status } : {}),
        ...(audio ? { audio_state: audio } : {}),
      };
  const result = useStudioCollection(viewer.scope, 'me_tracks_list', query);
  const drafts = useQuery({
    queryKey: [...studioKey(viewer.scope), 'me_tracks_list', 'draft-count'],
    enabled: overview,
    staleTime: 30000,
    queryFn: ({ signal }) =>
      authClient().request('me_tracks_list', {
        query: { status: 'draft', page_size: 1 },
        signal,
      }),
  });
  const published = useQuery({
    queryKey: [...studioKey(viewer.scope), 'me_tracks_list', 'published-count'],
    enabled: overview,
    staleTime: 30000,
    queryFn: ({ signal }) =>
      authClient().request('me_tracks_list', {
        query: { status: 'published', page_size: 1 },
        signal,
      }),
  });
  return (
    <>
      <header className="studio-heading">
        <div>
          <p className="muted">Your music, in your hands</p>
          <h1>{overview ? 'Creator Studio' : 'My tracks'}</h1>
          <p className="muted">
            {overview
              ? 'A space to shape your next release.'
              : 'Manage the tracks you own.'}
          </p>
        </div>
        {canCreate && (
          <Link className="action action-accent" to="/studio/new">
            Upload a track
          </Link>
        )}
      </header>
      {overview && (
        <>
          <div className="studio-summary">
            <span>{result.data?.pages[0]?.count ?? '…'} tracks</span>
            <span>{drafts.data?.count ?? '…'} drafts</span>
            <span>{published.data?.count ?? '…'} published</span>
          </div>
          <p className="muted">
            Storage in use: {bytes(account.used_bytes)} of{' '}
            {bytes(account.quota_bytes)}. Includes reservations and retained
            versions.
          </p>
          <Link
            className="discovery-link"
            to={`/profiles/${encodeURIComponent(account.username)}`}
          >
            View public profile
          </Link>
          <UploadActivity />
        </>
      )}
      {!overview && (
        <div className="studio-filters">
          <label>
            Publication
            <select
              value={status}
              onChange={(event) => {
                const next = new URLSearchParams(params);
                event.target.value
                  ? next.set('status', event.target.value)
                  : next.delete('status');
                setParams(next);
              }}
            >
              <option value="">All tracks</option>
              <option value="draft">Drafts</option>
              <option value="published">Published</option>
            </select>
          </label>
          <label>
            Active audio
            <select
              value={audio}
              onChange={(event) => {
                const next = new URLSearchParams(params);
                event.target.value
                  ? next.set('audio', event.target.value)
                  : next.delete('audio');
                setParams(next);
              }}
            >
              <option value="">All audio states</option>
              {['queued', 'processing', 'ready', 'failed'].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
        </div>
      )}
      <section className="content-section">
        <h2>{overview ? 'Your tracks' : 'Track collection'}</h2>
        <CollectionState
          result={result}
          label="Studio tracks"
          emptyMessage="Your private drafts and releases will appear here. Start by creating a track."
        >
          <ol className="studio-tracks">
            {result.items.map((track) => (
              <TrackRow key={track.id} track={track} />
            ))}
          </ol>
        </CollectionState>
      </section>
    </>
  );
}
function UploadActivity() {
  const { viewer } = useStudio();
  const result = useStudioCollection(viewer.scope, 'me_uploads_list', {
    state: 'pending',
  });
  return (
    <section className="content-section">
      <h2>Upload activity</h2>
      <CollectionState
        result={result}
        label="Uploads"
        emptyMessage="No pending uploads. Existing audio is managed from each track."
      >
        <ul className="studio-uploads">
          {result.items.map((upload) => (
            <li key={upload.id}>
              <Link to={`/studio/tracks/${upload.track}`}>
                {upload.track_title}
              </Link>
              <span>{upload.state}</span>
            </li>
          ))}
        </ul>
      </CollectionState>
    </section>
  );
}
