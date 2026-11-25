import { useId } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { CoverCard } from '../../components/Media';
import { Placeholder } from '../../components/Notice';
import { PlayTrack, QueueTrack } from '../playback/Controls';
import { CollectionState, imageUrl } from './Collection';

const explanations = {
  followed_artist: 'From an account you follow',
  liked_creator: 'From a creator whose track you liked',
};

function ShelfTrack({ track }) {
  const location = useLocation();
  const reasonId = useId();
  const reason = explanations[track.recommendation_reason];
  const names = (track.artist_details ?? [])
    .map((artist) => artist.name)
    .filter(Boolean);
  const subtitle = names.join(', ') || track.genre;
  return (
    <li className="discovery-sleeve">
      <Link
        className="track-navigation"
        aria-label={[track.title, subtitle].filter(Boolean).join(' ')}
        aria-describedby={reason ? reasonId : undefined}
        to={`/track/${encodeURIComponent(track.id)}`}
        state={{
          returnTo: location.pathname + location.search + location.hash,
        }}
      >
        <CoverCard
          title={track.title}
          subtitle={subtitle}
          image={imageUrl(track.artwork_url)}
        />
      </Link>
      {reason && (
        <p className="sleeve-reason" id={reasonId}>
          {reason}
        </p>
      )}
      <div className="sleeve-actions">
        <PlayTrack track={track} />
        <QueueTrack track={track} />
      </div>
    </li>
  );
}

export function DiscoveryShelf({
  title,
  subtitle,
  result,
  children,
  personalized = false,
}) {
  const id = useId();
  return (
    <section className="content-section discovery-section" aria-labelledby={id}>
      <div className="section-heading">
        <h2 id={id}>{title}</h2>
        <span>{subtitle}</span>
      </div>
      {children}
      {personalized && result.isPending ? (
        <p role="status" className="sleeve-reason">
          Loading recommendations…
        </p>
      ) : result.isPending ? (
        <div role="status" className="discovery-shelf shelf-placeholder">
          <span className="visually-hidden">Loading tracks…</span>
          <ul aria-hidden="true">
            {['first', 'second', 'third'].map((position) => (
              <li key={position}>
                <Placeholder kind="cover" />
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <CollectionState
          result={result}
          label={personalized ? 'Recommendations' : title}
        >
          <div
            className="discovery-shelf"
            role="group"
            tabIndex={0}
            aria-label={`Scroll ${title.toLowerCase()}`}
          >
            <ul>
              {result.items.map((track) => (
                <ShelfTrack key={track.id} track={track} />
              ))}
            </ul>
          </div>
        </CollectionState>
      )}
    </section>
  );
}
