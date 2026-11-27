import { Link, useLocation } from 'react-router-dom';
import { Cover, TrackLine } from '../../components/Media';
import { BlankState, Placeholder } from '../../components/Notice';
import { imageUrl } from '../discovery/Collection';
import { PlayTrack, QueueTrack } from '../playback/Controls';
import { clock } from '../track/data';
import { profilePath } from './data';

function MusicLink({ track, subtitle, children }) {
  const { pathname, search, hash } = useLocation();
  return (
    <Link
      className="track-navigation"
      to={`/track/${encodeURIComponent(track.id)}`}
      state={{ returnTo: pathname + search + hash }}
      aria-label={[track.title, subtitle].filter(Boolean).join(' · ')}
    >
      {children}
    </Link>
  );
}

function HighlightRow({ track }) {
  const artists = track.artist_details.map((artist) => artist.name).join(', ');
  const duration =
    track.duration > 0 ? clock(Math.round(track.duration) * 1000) : '';
  const subtitle = [artists, duration].filter(Boolean).join(' · ');
  return (
    <li className="artist-highlight-row">
      <MusicLink track={track} subtitle={subtitle}>
        <TrackLine
          title={track.title}
          subtitle={subtitle}
          image={imageUrl(track.artwork_url)}
        />
      </MusicLink>
      <PlayTrack track={track} />
      <QueueTrack track={track} />
    </li>
  );
}

function LatestRelease({ track }) {
  return (
    <section className="artist-latest" aria-labelledby="artist-latest-heading">
      <h2 id="artist-latest-heading">Latest release</h2>
      <MusicLink track={track}>
        <Cover url={imageUrl(track.artwork_url)} />
        <h3>{track.title}</h3>
      </MusicLink>
      <time className="social-caption" dateTime={track.published_at}>
        {new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(
          new Date(track.published_at),
        )}
      </time>
      <div className="artist-actions">
        <PlayTrack track={track} />
        <QueueTrack track={track} />
      </div>
    </section>
  );
}

function RelatedArtists({ artists }) {
  const { pathname, search, hash } = useLocation();
  return (
    <section
      className="artist-related"
      aria-labelledby="artist-related-heading"
    >
      <h2 id="artist-related-heading">Related artists</h2>
      <p className="social-caption">
        Artists credited together on public tracks.
      </p>
      <div
        className="discovery-shelf artist-related-shelf"
        role="group"
        tabIndex={0}
        aria-label="Scroll related artists"
      >
        <ul>
          {artists.map((artist) => (
            <li key={artist.id} className="discovery-sleeve">
              <Link
                to={profilePath(artist.username)}
                state={{ returnTo: pathname + search + hash }}
              >
                <Cover url={imageUrl(artist.avatar_url)} fallback="person" />
                <span>{artist.name}</span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

export function ArtistHighlights({ result }) {
  if (result.isPending)
    return <Placeholder label="Loading artist highlights" />;
  if (result.isError)
    return (
      <BlankState
        error
        heading="Artist highlights unavailable"
        onRetry={result.refetch}
      >
        The catalog below is still available.
      </BlankState>
    );
  const {
    tracks,
    latest,
    related_artists: artists,
    track_order: order,
  } = result.data;
  return (
    <>
      {(tracks.length > 0 || latest) && (
        <div
          className={`artist-highlights ${latest ? 'artist-has-release' : ''}`}
        >
          {tracks.length > 0 && (
            <section aria-labelledby="artist-highlight-heading">
              <h2 id="artist-highlight-heading">
                {order === 'popular' ? 'Popular tracks' : 'Featured tracks'}
              </h2>
              <ol className="artist-highlight-list">
                {tracks.map((track) => (
                  <HighlightRow key={track.id} track={track} />
                ))}
              </ol>
            </section>
          )}
          {latest && <LatestRelease track={latest} />}
        </div>
      )}
      {artists.length > 0 && <RelatedArtists artists={artists} />}
    </>
  );
}
