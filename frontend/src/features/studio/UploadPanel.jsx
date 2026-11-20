import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { UploadRights, uploadDeclaration } from './UploadRights';
import { Action } from '../../components/Action';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import {
  bytes,
  current,
  pending,
  problem,
  studioKey,
  useUploadStatus,
  useWriteGate,
  validateAudio,
} from './data';
const labels = {
  initialized: 'Ready for file transfer',
  receiving: 'Receiving file',
  uploaded: 'Transfer received — completion required',
  queued: 'Queued for processing',
  processing: 'Processing audio',
  ready: 'Ready — activated by the server',
  failed: 'Processing failed — previous ready audio is unchanged',
  rejected: 'Media rejected — choose a new file',
  cancelled: 'Upload cancelled',
  expired: 'Upload expired — start a new session',
};
export function UploadPanel({
  track,
  scope,
  settings,
  canUpload,
  existing,
  onChanged,
}) {
  const cache = useQueryClient();
  const [id, setId] = useState(existing?.id || null);
  const status = useUploadStatus(scope, id);
  const server = status.data || existing;
  const [file, setFile] = useState(null);
  const [phase, setPhase] = useState('');
  const [progress, setProgress] = useState(null);
  const [busy, setBusy] = useState(false);
  const [validation, setValidation] = useState('');
  const gate = useWriteGate(status.error);
  const controller = useRef(null);
  const lock = useRef(false);
  const key = useRef(null);
  const terminal = useRef(
    existing && !pending.includes(existing.state)
      ? existing.id + existing.state
      : null,
  );
  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => {
    if (
      !server ||
      pending.includes(server.state) ||
      terminal.current === server.id + server.state
    )
      return;
    terminal.current = server.id + server.state;
    key.current = null;
    void onChanged(server.state === 'ready');
  }, [server, onChanged]);
  function store(value) {
    current(scope);
    setId(value.id);
    cache.setQueryData([...studioKey(scope), 'upload', value.id], value);
  }
  async function run(operation, options = {}) {
    if (lock.current || gate.wait) return;
    lock.current = true;
    setBusy(true);
    gate.setError(null);
    setValidation('');
    try {
      current(scope);
      const result = await authClient().request(operation, options);
      current(scope);
      if (result?.id) store(result);
      else if (id) await status.refetch();
      await onChanged();
    } catch (error) {
      if (session.scope() === scope) gate.setError(error);
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  async function upload(event) {
    event.preventDefault();
    const declarationFields = new FormData(event.currentTarget);
    if (lock.current || gate.wait) return;
    const invalid = validateAudio(file, settings);
    if (invalid) {
      setValidation(invalid);
      return;
    }
    lock.current = true;
    setBusy(true);
    setProgress(null);
    gate.setError(null);
    setValidation('');
    controller.current = new AbortController();
    try {
      current(scope);
      setPhase('Preparing upload');
      key.current ??= crypto.randomUUID();
      const started = await authClient().request('tracks_uploads_create', {
        parameters: { id: track.id },
        payload: {
          expected_bytes: file.size,
          replace: !!track.audio_state,
          rights_declaration: uploadDeclaration(
            declarationFields,
            settings.rights_policy,
          ),
        },
        idempotencyKey: key.current,
        signal: controller.current.signal,
      });
      current(scope);
      store(started);
      if (started.state !== 'initialized')
        throw new Error(
          'Existing upload found. Refresh its state rather than transferring twice.',
        );
      setPhase('Uploading file');
      const form = new FormData();
      form.append('file', file);
      const received = await authClient().request('uploads_content_update', {
        parameters: { id: started.id },
        payload: form,
        signal: controller.current.signal,
        onUploadProgress: (event) => {
          if (session.scope() === scope) setProgress(event);
        },
      });
      current(scope);
      store(received);
      setPhase('Completing transfer');
      const completed = await authClient().request('uploads_complete_create', {
        parameters: { id: started.id },
        signal: controller.current.signal,
      });
      current(scope);
      store(completed);
      setPhase('');
      setFile(null);
      key.current = null;
      await onChanged();
    } catch (error) {
      if (session.scope() === scope) {
        gate.setError(error);
        setPhase('');
      }
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  const pendingServer = server && pending.includes(server.state);
  return (
    <section className="studio-upload" aria-labelledby="upload-heading">
      <h2 id="upload-heading">
        {track.audio_state === 'ready' ? 'Replace audio' : 'Audio upload'}
      </h2>
      {track.audio_state === 'ready' && (
        <p>
          Active audio remains playable while a replacement candidate is
          uploaded and processed. A failed candidate does not replace it.
        </p>
      )}
      {server && (
        <>
          <p role="status">
            {server.state === 'failed' && track.audio_state !== 'ready'
              ? 'Processing failed — retry when available'
              : labels[server.state] || 'Refreshing upload state'}
          </p>
          <p className="muted">
            Original: {bytes(server.expected_bytes)}
            {server.version?.duration
              ? ` · ${server.version.duration.toFixed(1)} seconds`
              : ''}
            . {server.retries_remaining} processing retries remaining.
          </p>
          {server.error && (
            <p>
              Processing could not complete (
              {server.error.replace(/[^a-zA-Z0-9_-]/g, '').slice(0, 80)}).
              Choose a different file or retry when available.
            </p>
          )}
          <div className="row">
            <Action
              tone="outline"
              disabled={busy || status.isFetching || gate.wait > 0}
              onClick={() => status.refetch()}
            >
              Refresh upload status
            </Action>
            {server.state === 'uploaded' && canUpload && (
              <Action
                disabled={busy || gate.wait > 0}
                onClick={() =>
                  run('uploads_complete_create', {
                    parameters: { id: server.id },
                  })
                }
              >
                Complete upload
              </Action>
            )}
            {server.retry_allowed && canUpload && (
              <Action
                disabled={busy || gate.wait > 0}
                onClick={() =>
                  run('uploads_retry_create', { parameters: { id: server.id } })
                }
              >
                Retry processing
              </Action>
            )}
            {server.cancel_allowed && (
              <Action
                tone="outline"
                disabled={busy || gate.wait > 0}
                onClick={() =>
                  run('uploads_destroy', { parameters: { id: server.id } })
                }
              >
                Cancel upload
              </Action>
            )}
          </div>
        </>
      )}
      {server &&
        ['initialized', 'receiving'].includes(server.state) &&
        !busy && (
          <p>
            Recovered incomplete transfer. Cancel this session, then select the
            original file again to start a whole-file upload.
          </p>
        )}
      {status.isError && (
        <p role="alert">
          Could not refresh the upload. The last confirmed state is shown.{' '}
          {problem(status.error)}
        </p>
      )}
      {!pendingServer && canUpload && (
        <form className="column" onSubmit={upload}>
          <label className="field">
            Audio file
            <input
              type="file"
              accept=".mp3,.wav,.flac,.aac,.m4a,.ogg,.opus"
              disabled={busy}
              onChange={(e) => {
                setFile(e.target.files?.[0] || null);
                key.current = null;
                setValidation('');
              }}
            />
          </label>
          <p className="muted">
            MP3, WAV, FLAC, AAC, M4A, Ogg Vorbis or Opus. Original limit{' '}
            {bytes(settings.max_audio_bytes)}; duration limit{' '}
            {settings.max_audio_seconds} seconds. Audio is checked before it is
            ready to play.
          </p>
          {file && (
            <p>
              {file.name} · {bytes(file.size)}
            </p>
          )}
          {file && settings.rights_policy && (
            <UploadRights policy={settings.rights_policy} busy={busy} />
          )}
          <Action
            type="submit"
            disabled={busy || gate.wait > 0 || !file || !settings.rights_policy}
          >
            {track.audio_state ? 'Upload replacement' : 'Upload audio'}
          </Action>
        </form>
      )}
      {busy && (
        <>
          <p role="status">{phase || 'Confirming server change…'}</p>
          {phase === 'Uploading file' && (
            <>
              <progress
                aria-label="File transfer"
                max={progress?.total || undefined}
                value={progress?.total ? progress.loaded : undefined}
              />
              <p>
                {progress?.total
                  ? `${Math.min(100, Math.floor((progress.loaded / progress.total) * 100))}% transferred`
                  : 'Transferring — size progress is not available yet.'}
              </p>
            </>
          )}
          {phase && (
            <Action tone="outline" onClick={() => controller.current?.abort()}>
              Stop transfer
            </Action>
          )}
        </>
      )}
      {validation && <p role="alert">{validation}</p>}
      {gate.error && (
        <p role="alert">
          {problem(gate.error)}
          {gate.wait ? ` Try again in ${gate.wait}s.` : ''}
        </p>
      )}
      <p className="muted">
        After transfer, your audio is processed before it is ready to play. You
        can leave and check its status later. Interrupted transfers need to be
        started again with the file.{' '}
        <Link to="/studio/tracks">Return to My Tracks</Link>
      </p>
    </section>
  );
}
