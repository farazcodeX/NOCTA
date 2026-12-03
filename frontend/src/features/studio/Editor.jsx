import { useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { Action } from '../../components/Action';
import { BlankState, Placeholder } from '../../components/Notice';
import { StudioArtwork } from './StudioArtwork';
import { useQueryClient } from '@tanstack/react-query';
import { usePlayer } from '../playback/Player';
import { SurfaceDialog } from '../../components/SurfaceDialog';
import { PlayTrack, QueueTrack } from '../playback/Controls';
import { authClient, safeDestination } from '../../authentication/client';
import { session } from '../../authentication/session';
import { useStudio } from './Studio';
import {
  studioKey,
  activeRestriction,
  current,
  problem,
  useRefreshStudio,
  useStudioCollection,
  useStudioQuery,
  useWriteGate,
} from './data';
import { MetadataForm } from './MetadataForm';
import { UploadPanel } from './UploadPanel';
function Configuration({ result }) {
  if (result.isPending) return <Placeholder label="Loading upload settings" />;
  return (
    <BlankState
      heading="Upload settings unavailable"
      error
      onRetry={() => result.refetch()}
    >
      Server limits must be loaded before choosing files.
    </BlankState>
  );
}
export function StudioNew() {
  const { account, viewer, settings, settingsResult, canCreate, checked } =
    useStudio();
  const navigate = useNavigate();
  const refresh = useRefreshStudio(viewer.scope);
  return (
    <>
      <header className="studio-heading">
        <div>
          <p className="muted">Start with a private draft</p>
          <h1>Upload a track</h1>
          <p className="muted">
            Save your track details, then choose its audio.
          </p>
        </div>
      </header>
      {!settings ? (
        <Configuration result={settingsResult} />
      ) : !checked ? (
        <p role="status">Checking permissions…</p>
      ) : !canCreate ? (
        <BlankState heading="Creator access required">
          A verified, unrestricted account is required to create and upload
          tracks.
        </BlankState>
      ) : (
        <MetadataForm
          key={viewer.scope}
          account={account}
          scope={viewer.scope}
          settings={settings}
          onSaved={async (track) => {
            await refresh(track.id);
            current(viewer.scope);
            navigate(`/studio/tracks/${track.id}`);
          }}
        />
      )}
    </>
  );
}
export function StudioEditor() {
  const { trackId } = useParams();
  const { viewer } = useStudio();
  const { state } = useLocation();
  const origin = state?.returnTo;
  const returnTo =
    typeof origin === 'string' &&
    (origin === '/studio/tracks' || origin.startsWith('/studio/tracks?')) &&
    safeDestination(origin) === origin
      ? origin
      : '/studio/tracks';
  return (
    <Editor
      key={`${viewer.scope}:${trackId}`}
      id={trackId}
      returnTo={returnTo}
    />
  );
}
function Editor({ id, returnTo }) {
  const cache = useQueryClient();
  const player = usePlayer();
  const studio = useStudio();
  const {
    viewer,
    account,
    settings,
    settingsResult,
    canUpload,
    canPublish,
    canEdit,
    content,
  } = studio;
  const result = useStudioQuery(viewer.scope, 'track', 'tracks_retrieve', {
    parameters: { id },
  });
  const uploads = useStudioCollection(viewer.scope, 'me_uploads_list', {
    track: id,
  });
  const refresh = useRefreshStudio(viewer.scope);
  const navigate = useNavigate();
  const gate = useWriteGate();
  const [confirm, setConfirm] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const lock = useRef(false);
  if (result.isPending) return <Placeholder label="Loading owned track" />;
  if (result.isError)
    return (
      <BlankState
        heading="Track unavailable"
        error
        onRetry={
          result.error?.status === 404 ? undefined : () => result.refetch()
        }
      >
        This track may be deleted, restricted or no longer available.
      </BlankState>
    );
  const track = result.data;
  if (track.owner !== account.id)
    return (
      <BlankState heading="Owner access required">
        Artist credits do not grant editing or upload permissions.{' '}
        <Link to={`/track/${id}`}>View track</Link>
      </BlankState>
    );
  const hidden = track.taken_down || activeRestriction(content, 'hide', id);
  async function change() {
    if (lock.current || gate.wait) return;
    lock.current = true;
    setBusy(true);
    gate.setError(null);
    setNotice('');
    try {
      current(viewer.scope);
      if (confirm === 'delete') {
        await authClient().request('tracks_destroy', { parameters: { id } });
        current(viewer.scope);
        player?.remove(id);
        await refresh(id, true);
        navigate(returnTo, { replace: true });
        return;
      }
      const next = confirm === 'publish' ? 'published' : 'draft';
      await authClient().request('tracks_publication_create', {
        parameters: { id },
        payload: { status: next },
      });
      current(viewer.scope);
      await refresh(id, true);
      setNotice(
        next === 'published'
          ? 'Publication confirmed. Visibility remains ' +
              track.visibility +
              '.'
          : 'Track returned to draft. Metadata and ready audio are retained.',
      );
      setConfirm('');
    } catch (error) {
      if (session.scope() === viewer.scope) gate.setError(error);
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  return (
    <>
      <header className="studio-heading">
        <div>
          <Link className="discovery-link studio-list-return" to={returnTo}>
            Back to My tracks
          </Link>
          <p className="muted">Track workspace</p>
          <h1>{track.title}</h1>
          <p className="muted">
            {track.status} · {track.visibility} ·{' '}
            {track.audio_state
              ? `Active audio ${track.audio_state}`
              : 'No active audio'}
          </p>
        </div>
        <StudioArtwork className="studio-artwork" track={track} />
      </header>
      {hidden && (
        <p role="alert">
          This track is restricted. Changes and uploads may be unavailable.
        </p>
      )}
      <div className="row studio-actions">
        {track.audio_state === 'ready' && (
          <>
            <PlayTrack track={track} />
            <QueueTrack track={track} />
            <Link to={`/track/${id}`}>Open track</Link>
          </>
        )}
        {track.status === 'draft' ? (
          <Action
            disabled={
              !canPublish || track.audio_state !== 'ready' || hidden || busy
            }
            onClick={() => setConfirm('publish')}
          >
            Publish track
          </Action>
        ) : (
          <Action
            tone="outline"
            disabled={hidden || busy || !canEdit}
            onClick={() => setConfirm('unpublish')}
          >
            Unpublish track
          </Action>
        )}
        <Action
          tone="outline"
          disabled={hidden || busy || !canEdit}
          onClick={() => setConfirm('delete')}
        >
          Delete track
        </Action>
      </div>
      <p className="muted">
        Only public, published, ready tracks are discoverable. Set visibility in
        metadata before publishing. Verification and server restrictions remain
        authoritative.
      </p>
      {notice && (
        <p role="status" className="studio-feedback">
          {notice}
        </p>
      )}
      {gate.error && !confirm && <p role="alert">{problem(gate.error)}</p>}
      {!settings ? (
        <Configuration result={settingsResult} />
      ) : (
        <>
          {uploads.isPending ? (
            <Placeholder label="Loading upload history" />
          ) : uploads.isError ? (
            <BlankState
              heading="Upload history unavailable"
              error
              onRetry={() => uploads.refetch()}
            >
              Refresh history before starting another upload.
            </BlankState>
          ) : (
            <UploadPanel
              key={uploads.items[0]?.id || 'new'}
              track={track}
              scope={viewer.scope}
              settings={settings}
              canUpload={canUpload && !hidden}
              existing={uploads.items[0]}
              returnTo={returnTo}
              onChanged={(activated = false) =>
                refresh(id, activated && track.status === 'published')
              }
            />
          )}
          {!hidden && canEdit && (
            <section className="content-section">
              <h2>Track metadata</h2>
              <MetadataForm
                key={track.updated_at}
                track={track}
                account={account}
                scope={viewer.scope}
                settings={settings}
                onSaved={async (saved, artworkChanged) => {
                  if (artworkChanged) {
                    await cache.invalidateQueries({
                      queryKey: [...studioKey(viewer.scope), 'artwork', id],
                    });
                    await cache.invalidateQueries({
                      queryKey: ['track-artwork', id, viewer.scope],
                    });
                  }
                  await refresh(id, track.status === 'published');
                  if (session.scope() === viewer.scope)
                    setNotice('Metadata saved.');
                }}
              />
            </section>
          )}
        </>
      )}
      <SurfaceDialog
        visible={!!confirm}
        dismiss={() => {
          if (!busy) setConfirm('');
        }}
        heading={
          confirm === 'delete'
            ? 'Delete track'
            : confirm === 'publish'
              ? 'Publish track'
              : 'Unpublish track'
        }
      >
        <p>
          {confirm === 'delete'
            ? 'Delete this track from your collection? It will become unavailable and be removed from playlists. Storage is released according to the retention policy.'
            : confirm === 'publish'
              ? `Publish this ${track.visibility} track? ${track.visibility === 'private' ? 'It stays private until you change visibility.' : 'Followers may receive a publication notification.'}`
              : 'Return this track to draft? Public access will be revoked; metadata and ready audio stay available to you.'}
        </p>
        {gate.error && <p role="alert">{problem(gate.error)}</p>}
        <div className="row studio-actions">
          <Action
            tone={confirm === 'delete' ? 'danger' : 'accent'}
            disabled={busy || gate.wait > 0}
            onClick={change}
          >
            {busy
              ? 'Confirming…'
              : gate.wait
                ? `Try again in ${gate.wait}s`
                : confirm === 'delete'
                  ? 'Confirm delete'
                  : confirm === 'publish'
                    ? 'Confirm publish'
                    : 'Confirm unpublish'}
          </Action>
          <Action tone="outline" disabled={busy} onClick={() => setConfirm('')}>
            Keep editing
          </Action>
        </div>
      </SurfaceDialog>
    </>
  );
}
