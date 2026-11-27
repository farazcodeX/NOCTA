import { profilePath } from '../social/data';
import { PlayTrack, QueueTrack } from '../playback/Controls';
import { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  Cover,
  ArtistTile,
  TrackLine,
  CoverCard,
} from '../../components/Media';
import { BlankState, Placeholder } from '../../components/Notice';
import { Action } from '../../components/Action';
import { useCollection } from './data';
import { apiOrigin } from '../../services/origin';

export function imageUrl(value) {
  if (!value) return undefined;
  try {
    const origin = apiOrigin(
      import.meta.env.VITE_API_ORIGIN,
      window.location.origin,
    );
    const url = new URL(value, origin);
    // The backend serves authorized artwork itself; do not send referrers to arbitrary hosts.
    if (
      url.origin !== origin ||
      !['https:', 'http:'].includes(url.protocol) ||
      url.username ||
      url.password
    )
      return undefined;
    return url.href;
  } catch {
    return undefined;
  }
}
// Only public catalog artwork belongs on decorative surfaces.
export function artworkStyle(publicUrl) {
  const url = imageUrl(publicUrl);
  return url ? { '--catalog-art': `url(${JSON.stringify(url)})` } : undefined;
}
export function TrackCard({ track, row = false, index }) {
  const names = (track.artist_details ?? [])
    .map((artist) => artist.name)
    .filter(Boolean);
  const subtitle = [
    names.join(', '),
    track.genre,
    Number.isFinite(track.duration)
      ? `${Math.floor(track.duration / 60)}:${String(Math.floor(track.duration % 60)).padStart(2, '0')}`
      : '',
  ]
    .filter(Boolean)
    .join(' · ');
  const location = useLocation();
  return (
    <div className="playable-track">
      <Link
        className="track-navigation"
        aria-label={[row ? index + 1 : '', track.title, subtitle]
          .filter(Boolean)
          .join(' ')}
        to={`/track/${encodeURIComponent(track.id)}`}
        state={{
          returnTo: location.pathname + location.search + location.hash,
        }}
      >
        {row ? (
          <TrackLine
            title={track.title}
            subtitle={subtitle}
            image={imageUrl(track.artwork_url)}
            number={index + 1}
          />
        ) : (
          <CoverCard
            title={track.title}
            subtitle={subtitle}
            image={imageUrl(track.artwork_url)}
          />
        )}
      </Link>
      <div className="track-play-action">
        <PlayTrack track={track} />
      </div>
    </div>
  );
}
export function ArtistCard({ artist }) {
  const location = useLocation();
  return (
    <ArtistTile
      name={
        [artist.first_name, artist.last_name].filter(Boolean).join(' ') ||
        artist.username
      }
      image={imageUrl(artist.avatar_url)}
      action={
        <Link
          className="discovery-link"
          to={profilePath(artist.username)}
          state={{
            returnTo: location.pathname + location.search + location.hash,
          }}
        >
          View profile
          <span className="visually-hidden"> for {artist.username}</span>
        </Link>
      }
    />
  );
}
export function SearchResult({ result }) {
  const location = useLocation();
  const state = {
    returnTo: location.pathname + location.search + location.hash,
  };
  const track = {
    id: result.entity_id,
    title: result.label,
    artwork_url: result.image_url,
    visibility: 'public',
    artist_details: result.byline ? [{ name: result.byline }] : [],
  };
  const content = (
    <>
      <Cover
        url={imageUrl(result.image_url)}
        round={['profile', 'artist'].includes(result.kind)}
      />
      <div>
        <h3>{result.label}</h3>
        {result.byline ? (
          <p>@{result.byline}</p>
        ) : (
          result.summary && <p>{result.summary}</p>
        )}
      </div>
    </>
  );
  return result.kind === 'track' ? (
    <div className="playable-track">
      <Link
        className="search-result track-navigation"
        to={`/track/${encodeURIComponent(result.entity_id)}`}
        state={state}
      >
        {content}
      </Link>
      <div className="track-play-action">
        <PlayTrack track={track} />
        <QueueTrack track={track} />
      </div>
    </div>
  ) : result.kind === 'playlist' ? (
    <Link
      className="search-result"
      state={state}
      to={`/playlists/${result.entity_id}`}
    >
      {content}
    </Link>
  ) : (
    <Link
      className="search-result"
      state={state}
      to={profilePath(result.label)}
    >
      {content}
    </Link>
  );
}
export function CollectionState({ result, label, children, emptyMessage }) {
  const delay =
    result.error?.waitSeconds ?? (result.error?.status === 429 ? 60 : 0);
  const waitUntil = result.errorUpdatedAt + delay * 1000;
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (!result.isError) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [result.isError]);
  const wait = delay > 0 ? Math.max(0, Math.ceil((waitUntil - now) / 1000)) : 0;
  if (result.isPending)
    return (
      <div className="collection-loading" aria-label={`Loading ${label}`}>
        <Placeholder label={`Loading ${label}`} kind="card" />
        <Placeholder label="Loading item" kind="card" />
        <Placeholder label="Loading item" kind="card" />
      </div>
    );
  return (
    <>
      {result.items.length > 0
        ? children
        : !result.isError && (
            <BlankState heading={`No ${label.toLowerCase()} yet`}>
              {emptyMessage ||
                'There’s nothing to show here right now. Try another filter or return later.'}
            </BlankState>
          )}
      {result.isError && (
        <div role="alert" className="collection-error">
          <h3>
            {result.error?.status === 429
              ? 'A little breathing room'
              : `Couldn’t load ${label.toLowerCase()}`}
          </h3>
          <p>
            {result.error?.status === 429
              ? 'Too many requests. Please wait before trying again.'
              : 'Please check your connection and try again.'}
          </p>
          <Action
            tone="outline"
            disabled={wait > 0 || result.isFetching}
            onClick={() =>
              result.isFetchNextPageError
                ? result.fetchNextPage()
                : result.refetch()
            }
          >
            {wait > 0 ? `Try again in ${wait}s` : 'Try again'}
          </Action>
        </div>
      )}
      {result.hasNextPage && !result.isError && (
        <Action
          tone="outline"
          disabled={result.isFetchingNextPage}
          onClick={() => result.fetchNextPage()}
        >
          {result.isFetchingNextPage
            ? 'Loading more…'
            : `Load more ${label.toLowerCase()}`}
        </Action>
      )}
    </>
  );
}
export function TrackCollection({
  title,
  mode,
  row = false,
  filters = {},
  pageSize = 12,
}) {
  const result = useCollection(
    'discovery_tracks_retrieve',
    { mode, ...filters },
    true,
    pageSize,
  );
  return (
    <section className="content-section discovery-section" aria-label={title}>
      <div className="section-heading">
        <h2>{title}</h2>
        <span>
          {mode === 'trending' || mode === 'popular'
            ? 'Public listening activity'
            : 'From the catalog'}
        </span>
      </div>
      <CollectionState result={result} label={title}>
        <div
          className={row ? 'discovery-track-list' : 'discovery-collection'}
          tabIndex={row ? undefined : 0}
          role={row ? undefined : 'group'}
          aria-label={row ? undefined : `${title} collection`}
        >
          {result.items.map((track, index) => (
            <TrackCard key={track.id} track={track} row={row} index={index} />
          ))}
        </div>
      </CollectionState>
    </section>
  );
}
export function ArtistCollection() {
  const result = useCollection('discovery_artists_list');
  return (
    <section className="content-section discovery-section" aria-label="Artists">
      <h2>Artists</h2>
      <CollectionState result={result} label="Artists">
        <div className="discovery-artists">
          {result.items.map((artist) => (
            <ArtistCard key={artist.id} artist={artist} />
          ))}
        </div>
      </CollectionState>
    </section>
  );
}
export function PlaylistCollection() {
  const result = useCollection('discovery_playlists_list');
  return (
    <section
      className="content-section discovery-section"
      aria-label="Public playlists"
    >
      <h2>Public playlists</h2>
      <CollectionState result={result} label="Playlists">
        <div
          className="discovery-collection"
          tabIndex={0}
          role="group"
          aria-label="Playlist collection"
        >
          {result.items.map((playlist) => (
            <Link key={playlist.id} to={`/playlists/${playlist.id}`}>
              <CoverCard
                title={playlist.title}
                subtitle={playlist.description}
                image={imageUrl(playlist.artwork_url)}
              />
            </Link>
          ))}
        </div>
      </CollectionState>
    </section>
  );
}
