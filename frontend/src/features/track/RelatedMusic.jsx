import { Link } from 'react-router-dom';
import { Action } from '../../components/Action';
import { TrackLine } from '../../components/Media';
import { CollectionState, imageUrl } from '../discovery/Collection';
import { useCollection } from '../discovery/data';
import { PlayTrack, QueueTrack } from '../playback/Controls';
import { clock } from './data';

export function RelatedMusic({ seed }) {
  const pageSize = 4;
  const result = useCollection(
    'discovery_tracks_retrieve',
    { mode: 'related', track: seed },
    true,
    pageSize,
  );
  // A refresh can discover that the seed has lost public eligibility.
  const items = result.isError
    ? []
    : result.items.filter((track) => track.id !== seed);
  return (
    <section className="track-related" aria-labelledby="related-heading">
      <h2 id="related-heading">Related music</h2>
      {result.isPending ? (
        <div className="related-loading" role="status">
          <span className="visually-hidden">Loading related music</span>
          {Array.from({ length: pageSize }, (_, index) => (
            <div className="related-placeholder" aria-hidden="true" key={index}>
              <span className="placeholder" />
              <span className="placeholder" />
            </div>
          ))}
        </div>
      ) : [403, 404].includes(result.error?.status) &&
        !result.isFetchNextPageError ? (
        <>
          <p className="muted" role="status">
            Related music is unavailable for this track.
          </p>
          <Action
            tone="outline"
            disabled={result.isFetching}
            onClick={() => result.refetch()}
          >
            Try again
          </Action>
        </>
      ) : !result.isError && !items.length ? (
        <p className="muted">No related tracks yet.</p>
      ) : (
        <CollectionState result={{ ...result, items }} label="Related tracks">
          <ul className="related-list">
            {items.map((track) => {
              const artists = (track.artist_details || [])
                .map((artist) => artist.name)
                .filter(Boolean);
              const duration =
                Number.isFinite(track.duration) && track.duration > 0
                  ? clock(Math.floor(track.duration) * 1000)
                  : null;
              return (
                <li key={track.id}>
                  <Link
                    className="track-navigation"
                    to={`/track/${track.id}`}
                    state={{ returnTo: `/track/${seed}` }}
                  >
                    <TrackLine
                      title={track.title}
                      subtitle={[artists.join(', '), duration]
                        .filter(Boolean)
                        .join(' · ')}
                      image={imageUrl(track.artwork_url)}
                    />
                  </Link>
                  <PlayTrack track={track} />
                  <QueueTrack track={track} />
                </li>
              );
            })}
          </ul>
        </CollectionState>
      )}
    </section>
  );
}
