import { Music2 } from 'lucide-react';
import type { ReactNode } from 'react';

export function Artwork({
  src,
  alt = '',
  size = 'full',
  round = false,
}: {
  src?: string | null;
  alt?: string;
  size?: 'sm' | 'md' | 'lg' | 'full';
  round?: boolean;
}) {
  return (
    <span
      className={`artwork artwork--${size} ${round ? 'artwork--round' : ''}`}
    >
      {src ? (
        <img
          src={src}
          alt={alt}
          loading="lazy"
          decoding="async"
          width="400"
          height="400"
          onError={(event) => {
            event.currentTarget.hidden = true;
          }}
        />
      ) : (
        <Music2 aria-hidden="true" />
      )}
    </span>
  );
}
export function TrackRow({
  title,
  artist,
  artwork,
  duration,
  index,
  trailing,
}: {
  title: string;
  artist: string;
  artwork?: string | null;
  duration?: string;
  index?: number;
  trailing?: ReactNode;
}) {
  return (
    <div className="track-row">
      {index !== undefined && <span className="track-index">{index}</span>}
      <Artwork src={artwork} size="md" />
      <div className="track-copy">
        <h3>{title}</h3>
        <p>{artist}</p>
      </div>
      {duration && <span className="track-duration">{duration}</span>}
      {trailing}
    </div>
  );
}
export function PlaylistCard({
  title,
  description,
  artwork,
}: {
  title: string;
  description: string;
  artwork?: string | null;
}) {
  return (
    <article className="media-card">
      <Artwork src={artwork} />
      <h3>{title}</h3>
      <p>{description}</p>
    </article>
  );
}
export function ArtistCard({
  name,
  artwork,
  action,
}: {
  name: string;
  artwork?: string | null;
  action?: ReactNode;
}) {
  return (
    <article className="artist-card">
      <Artwork src={artwork} size="lg" round />
      <div>
        <h3>{name}</h3>
        <p className="text-secondary">Artist</p>
      </div>
      {action}
    </article>
  );
}
