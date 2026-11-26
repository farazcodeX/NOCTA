import { RelatedMusic } from './RelatedMusic';
import { ReportAction } from '../safety/ReportAction';
import { LinkedComment } from '../notifications/LinkedComment';
import { profilePath } from '../social/data';
import { LikeTrack, AddToPlaylist } from '../library/TrackActions';
import {
  PlayTrack,
  QueueTrack,
  Waveform,
  QueueControls,
} from '../playback/Controls';
import { usePlayer } from '../playback/Player';
import { useEffect, useRef, useState } from 'react';
import {
  Link,
  matchPath,
  useLocation,
  useNavigationType,
  useParams,
} from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Action } from '../../components/Action';
import { Cover } from '../../components/Media';
import { Placeholder } from '../../components/Notice';
import { Symbol } from '../../components/Symbol';
import {
  authClient,
  safeDestination,
  signInPath,
} from '../../authentication/client';
import { session } from '../../authentication/session';
import {
  artworkStyle,
  imageUrl,
  CollectionState,
} from '../discovery/Collection';
import {
  clock,
  dateLabel,
  detailKey,
  timestampMs,
  useComments,
  useTrack,
  useViewer,
  validId,
} from './data';

function useWait(error) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (!error) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [error]);
  const deadline =
    (error?.receivedAt || 0) +
    (error?.waitSeconds ?? (error?.status === 429 ? 60 : 0)) * 1000;
  return Math.max(
    0,
    Math.ceil((deadline - Math.max(now, error?.receivedAt || 0)) / 1000),
  );
}
function Failure({ error, retry, busy, heading = 'Couldn’t load this track' }) {
  const wait = useWait(error);
  return (
    <div className="collection-error" role="alert">
      <h1>{error?.status === 429 ? 'A little breathing room' : heading}</h1>
      <p>
        {error?.status === 429
          ? 'Too many requests. Please wait before trying again.'
          : 'Check your connection and try again.'}
      </p>
      {retry && (
        <Action tone="outline" disabled={busy || wait > 0} onClick={retry}>
          {wait ? `Try again in ${wait}s` : 'Try again'}
        </Action>
      )}
    </div>
  );
}
function TrackLoading() {
  return (
    <div className="track-loading" aria-label="Loading track detail">
      <Placeholder kind="card" label="Loading artwork" />
      <div className="column">
        <Placeholder label="Loading title" />
        <Placeholder label="Loading artists" />
        <Placeholder label="Loading metadata" />
      </div>
      <Placeholder label="Loading comments" />
    </div>
  );
}
function Artwork({ track, scope }) {
  // Private images require bearer authorization; tokens never enter an image URL.
  const secured =
    track.visibility === 'private' && !!session.read() && !!track.artwork_url;
  const image = useQuery({
    queryKey: ['track-artwork', track.id, scope],
    networkMode: 'always',
    enabled: secured,
    retry: false,
    queryFn: ({ signal }) =>
      authClient().request('tracks_artwork_retrieve', {
        parameters: { id: track.id },
        responseType: 'image',
        signal,
      }),
  });
  if (secured && image.data && !image.isError)
    return <BlobArtwork blob={image.data} title={track.title} />;
  return (
    <Cover
      className="track-artwork"
      url={secured ? undefined : imageUrl(track.artwork_url)}
      description={track.artwork_url ? `Artwork for ${track.title}` : ''}
    />
  );
}
function BlobArtwork({ blob, title }) {
  const target = useRef(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!target.current) return;
    const url = URL.createObjectURL(blob);
    target.current.src = url;
    return () => URL.revokeObjectURL(url);
  }, [blob]);
  return (
    <div className="cover track-artwork">
      {failed ? (
        <Symbol name="music" />
      ) : (
        <img
          ref={target}
          alt={`Artwork for ${title}`}
          width="400"
          height="400"
          onError={() => setFailed(true)}
        />
      )}
    </div>
  );
}

function Repost({ track, viewer, writable, refresh }) {
  const lock = useRef(false);
  const mutation = useMutation({
    networkMode: 'always',
    mutationFn: () =>
      authClient().request(
        track.social?.reposted
          ? 'tracks_repost_destroy'
          : 'tracks_repost_update',
        { parameters: { id: track.id } },
      ),
    onSuccess: async () => {
      if (session.scope() === viewer.scope) await refresh();
    },
  });
  const wait = useWait(mutation.error);
  async function toggle() {
    if (lock.current || !viewer.signedIn || !writable || wait) return;
    lock.current = true;
    try {
      await mutation.mutateAsync();
    } catch {
      /* The mutation owns its error state. */
    } finally {
      lock.current = false;
    }
  }
  return (
    <div className="repost-control">
      <Action
        tone="outline"
        className="track-repost"
        aria-pressed={track.social?.reposted === true}
        disabled={!writable || mutation.isPending || wait > 0}
        onClick={toggle}
      >
        <Symbol name="repeat" />
        {mutation.isPending
          ? 'Updating…'
          : track.social?.reposted
            ? 'Reposted'
            : 'Repost'}
      </Action>
      {mutation.isError && (
        <p role="alert">
          {wait
            ? `Please wait ${wait}s before retrying.`
            : 'Repost wasn’t confirmed. Try again to confirm its state.'}
        </p>
      )}
    </div>
  );
}
function Composer({ track, viewer, refresh }) {
  const [body, setBody] = useState('');
  const [stamp, setStamp] = useState('');
  const [problem, setProblem] = useState('');
  const [notice, setNotice] = useState('');
  const attempt = useRef(null),
    lock = useRef(false);
  const mutation = useMutation({
    networkMode: 'always',
    mutationFn: ({ payload, key }) =>
      authClient().request('tracks_comments_create', {
        parameters: { id: track.id },
        payload,
        idempotencyKey: key,
      }),
    onSuccess: async () => {
      if (session.scope() !== viewer.scope) return;
      setBody('');
      setStamp('');
      attempt.current = null;
      setNotice('Comment posted.');
      await refresh();
    },
  });
  const wait = useWait(mutation.error);
  async function submit(event) {
    event.preventDefault();
    if (lock.current || !viewer.signedIn || wait) return;
    setProblem('');
    setNotice('');
    let payload;
    try {
      if (!body.trim() || body.trim().length > 2000)
        throw new Error('Write a comment using 1–2,000 characters.');
      payload = {
        body: body.trim(),
        timestamp_ms: timestampMs(stamp, track.duration),
      };
    } catch (error) {
      setProblem(error.message);
      return;
    }
    const signature = JSON.stringify(payload);
    if (attempt.current?.signature !== signature)
      attempt.current = { signature, key: crypto.randomUUID() };
    lock.current = true;
    try {
      await mutation.mutateAsync({ payload, key: attempt.current.key });
    } catch {
      /* Preserve draft and idempotency key for explicit retry. */
    } finally {
      lock.current = false;
    }
  }
  return (
    <form
      className="track-composer material track-glass"
      onSubmit={submit}
      aria-label="Write a comment"
    >
      <label htmlFor="comment-body">Join the conversation</label>
      <textarea
        id="comment-body"
        value={body}
        maxLength={2000}
        rows={3}
        placeholder="What stayed with you?"
        required
        disabled={mutation.isPending}
        onChange={(event) => {
          setBody(event.target.value);
          setNotice('');
        }}
        aria-describedby="comment-help comment-problem"
      />
      <div className="composer-footer">
        <label htmlFor="comment-timestamp">
          Timestamp <span className="muted">(optional)</span>
          <input
            id="comment-timestamp"
            value={stamp}
            onChange={(event) => setStamp(event.target.value)}
            disabled={mutation.isPending}
            maxLength={12}
            placeholder="1:32"
            inputMode="text"
            autoComplete="off"
            aria-describedby="comment-help comment-problem"
          />
        </label>
        <Action type="submit" disabled={mutation.isPending || wait > 0}>
          {mutation.isPending
            ? 'Posting…'
            : wait
              ? `Wait ${wait}s`
              : 'Post comment'}
        </Action>
      </div>
      <p id="comment-help" className="composer-help">
        {body.length}/2,000 · Add a moment as minutes:seconds. Timestamps are
        seekable moments.
      </p>
      <div id="comment-problem">
        {problem && <p role="alert">{problem}</p>}
        {mutation.isError && (
          <p role="alert">
            {mutation.error?.status === 400
              ? 'Check the comment and timestamp. The timestamp must fit the track.'
              : [401, 403, 404].includes(mutation.error?.status)
                ? 'This comment can’t be posted. Your session or access may have changed.'
                : 'Your comment wasn’t confirmed. Your draft is saved here; retry with Post comment.'}
          </p>
        )}
      </div>
      <p role="status">{notice}</p>
    </form>
  );
}
function Discussion({ track, viewer, writable, refresh }) {
  const signIn = signInPath(useLocation());
  const player = usePlayer();
  const [ordering, setOrdering] = useState('-created_at');
  const comments = useComments(track.id, viewer.scope, ordering);
  return (
    <section className="track-discussion" aria-labelledby="discussion-heading">
      <div className="discussion-heading">
        <h2 id="discussion-heading">
          Conversation <span>{track.social?.comments_count ?? '—'}</span>
        </h2>
        <label>
          Sort comments
          <select
            value={ordering}
            onChange={(event) => setOrdering(event.target.value)}
          >
            <option value="-created_at">Newest first</option>
            <option value="created_at">Oldest first</option>
            <option value="timestamp_ms">Timestamp first</option>
          </select>
        </label>
      </div>
      {viewer.signedIn ? (
        writable ? (
          <Composer track={track} viewer={viewer} refresh={refresh} />
        ) : (
          <p className="discussion-note">
            Discussion and reposting are available for public, published tracks.
          </p>
        )
      ) : (
        <p className="discussion-note">
          <Link to={signIn}>Sign in</Link> to leave a comment or repost this
          track.
        </p>
      )}
      <LinkedComment scope={viewer.scope} />
      <CollectionState result={comments} label="Comments">
        <ol className="track-comments">
          {comments.items.map((comment) => (
            <li key={comment.id}>
              <span className="comment-avatar" aria-hidden="true">
                <Symbol name="person" />
              </span>
              <article>
                <div className="comment-byline">
                  <h3>
                    {comment.author ? (
                      <Link to={profilePath(comment.author)}>
                        {comment.author}
                      </Link>
                    ) : (
                      'Listener'
                    )}
                  </h3>
                  {dateLabel(comment.created_at) && (
                    <time dateTime={comment.created_at}>
                      {dateLabel(comment.created_at)}
                    </time>
                  )}
                  {clock(comment.timestamp_ms) !== null && (
                    <button
                      type="button"
                      onClick={() =>
                        player?.track?.id === track.id
                          ? player.seek(comment.timestamp_ms / 1000)
                          : player?.play(track, comment.timestamp_ms / 1000)
                      }
                      className="comment-timestamp"
                      aria-label={`At ${clock(comment.timestamp_ms)}`}
                    >
                      {clock(comment.timestamp_ms)}
                    </button>
                  )}
                </div>
                <p>{comment.body}</p>
                {writable && (
                  <ReportAction
                    kind="comment"
                    id={comment.id}
                    title={
                      comment.author
                        ? `Comment by @${comment.author}`
                        : 'Comment'
                    }
                  />
                )}
              </article>
            </li>
          ))}
        </ol>
      </CollectionState>
    </section>
  );
}
function TrackContent({ track, viewer, query }) {
  const signIn = signInPath(useLocation());
  const cache = useQueryClient();
  const [opaque, setOpaque] = useState(false);
  const surface = useRef(null);
  useEffect(() => {
    const shell = surface.current?.closest('.track-shell');
    if (!shell) return;
    shell.dataset.opaque = String(opaque);
    return () => {
      delete shell.dataset.opaque;
    };
  }, [opaque]);
  const [keyboard, setKeyboard] = useState(false);
  useEffect(() => {
    const viewport = window.visualViewport;
    if (!viewport) return;
    const update = () =>
      setKeyboard(window.innerHeight - viewport.height > 150);
    viewport.addEventListener('resize', update);
    update();
    return () => viewport.removeEventListener('resize', update);
  }, []);
  const writable =
    track.visibility === 'public' &&
    track.status === 'published' &&
    track.audio_state === 'ready' &&
    !track.taken_down;
  async function refresh() {
    await Promise.all([
      cache.invalidateQueries({ queryKey: detailKey(track.id, viewer.scope) }),
      cache.invalidateQueries({
        queryKey: ['track-comments', track.id, viewer.scope],
      }),
      cache.invalidateQueries({ queryKey: ['discovery'] }),
      cache.invalidateQueries({ queryKey: ['social', viewer.scope] }),
    ]);
  }
  const artists = (track.artist_details || []).filter((artist) => artist.name);
  const duration =
    Number.isFinite(track.duration) && track.duration > 0
      ? clock(Math.round(track.duration * 1000))
      : null;
  const published = track.published_at || track.created_at;
  return (
    <div
      ref={surface}
      className={`track-detail ${keyboard ? 'track-keyboard' : ''}`}
      data-opaque={opaque}
    >
      <header
        className="track-hero catalog-atmosphere"
        style={artworkStyle(track.visibility === 'public' && track.artwork_url)}
      >
        <Artwork track={track} scope={viewer.scope} />
        <div className="track-identity">
          <div className="track-kicker">
            <span>{track.genre || 'Track'}</span>
            {track.visibility !== 'public' && (
              <span className="track-visibility">{track.visibility}</span>
            )}
          </div>
          <h1>{track.title}</h1>
          <div className="track-artists">
            {artists.length ? (
              artists.map((artist) => (
                <Link
                  key={artist.id}
                  to={
                    artist.username
                      ? profilePath(artist.username)
                      : `/discover?artist=${encodeURIComponent(artist.id)}`
                  }
                >
                  <Cover url={imageUrl(artist.avatar_url)} round />
                  <span>{artist.name}</span>
                </Link>
              ))
            ) : (
              <p className="muted">Artist details unavailable</p>
            )}
          </div>
          <div className="track-facts">
            {duration && <span>{duration}</span>}
            {dateLabel(published) && (
              <time dateTime={published}>{dateLabel(published)}</time>
            )}
            {track.status !== 'published' && <span>{track.status}</span>}
            {track.taken_down && <span>Unavailable</span>}
          </div>
          <div className="track-actions material track-glass">
            <PlayTrack track={track} />
            <QueueTrack track={track} />
            <LikeTrack track={track} />
            <AddToPlaylist track={track} />
            <QueueControls />
            {writable && (
              <ReportAction kind="track" id={track.id} title={track.title} />
            )}
            {viewer.signedIn ? (
              <Repost
                track={track}
                viewer={viewer}
                writable={writable}
                refresh={refresh}
              />
            ) : (
              <Link className="action action-outline" to={signIn}>
                <Symbol name="repeat" />
                Sign in to repost
              </Link>
            )}
            <span>{track.social?.reposts_count ?? '—'} reposts</span>
            <a href="#discussion-heading">
              {track.social?.comments_count ?? '—'} comments
            </a>
          </div>
        </div>
      </header>
      <Waveform track={track} />
      <div className="track-body">
        <section className="track-about" aria-labelledby="about-track">
          <h2 id="about-track">About this track</h2>
          {track.description ? (
            <p>{track.description}</p>
          ) : (
            <p className="muted">No description added.</p>
          )}
          {track.tags?.length > 0 && (
            <ul aria-label="Track tags" className="track-tags">
              {track.tags.map((tag) => (
                <li key={tag}>
                  <Link to={`/discover?tag=${encodeURIComponent(tag)}`}>
                    #{tag}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
        {writable && <RelatedMusic seed={track.id} />}
        <Discussion
          track={track}
          viewer={viewer}
          writable={writable}
          refresh={refresh}
        />
      </div>
      <footer className="track-preferences">
        <button
          className="material-toggle"
          aria-pressed={opaque}
          onClick={() => setOpaque(!opaque)}
        >
          <span className="material-toggle-thumb" aria-hidden="true" />
          Reduce transparency
        </button>
        <span>Keep the focus on the music.</span>
      </footer>
      {query.isFetching && (
        <span className="visually-hidden" role="status">
          Updating track details
        </span>
      )}
    </div>
  );
}
const trackOrigins = [
  ['/', 'home'],
  ['/discover', 'discovery'],
  ['/track/:trackId', 'track'],
  ['/search', 'search'],
  ['/profiles/:username', 'profile'],
  ['/library', 'library'],
  ['/playlists/:playlistId', 'playlist'],
];
export default function TrackDetail() {
  const { trackId } = useParams();
  const viewer = useViewer();
  const query = useTrack(trackId, viewer.scope);
  const location = useLocation();
  const navigationType = useNavigationType();
  useEffect(() => {
    if (navigationType !== 'POP') window.scrollTo(0, 0);
  }, [trackId, navigationType]);
  const back = safeDestination(location.state?.returnTo);
  const source = trackOrigins.find(([path]) =>
    matchPath(path, back.split(/[?#]/)[0]),
  );
  const unavailable =
    !validId(trackId) || [403, 404].includes(query.error?.status);
  return (
    <div className="track-page">
      <Link className="track-back" to={source ? back : '/discover'}>
        ← Back to {source?.[1] ?? 'discovery'}
      </Link>
      {unavailable ? (
        <section className="track-unavailable">
          <Symbol name="music" />
          <h1>Track unavailable</h1>
          <p>This track can’t be opened. Explore the catalog for more music.</p>
          <Link className="action action-outline" to="/discover">
            Explore tracks
          </Link>
        </section>
      ) : query.isPending ? (
        <TrackLoading />
      ) : query.isError ? (
        <Failure
          error={query.error}
          busy={query.isFetching}
          retry={() => query.refetch()}
        />
      ) : (
        <TrackContent
          key={`${trackId}:${viewer.scope}`}
          track={query.data}
          viewer={viewer}
          query={query}
        />
      )}
    </div>
  );
}
