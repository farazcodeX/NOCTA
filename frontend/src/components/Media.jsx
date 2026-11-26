import { useState } from 'react';
import { Symbol } from './Symbol';
export function Cover({
  url,
  description = '',
  className = '',
  round = false,
  fallback = 'music',
  onImageError,
}) {
  const [failed, setFailed] = useState(null);
  return (
    <div className={`cover ${round ? 'round-cover' : ''} ${className}`}>
      {url && failed !== url ? (
        <img
          src={url}
          referrerPolicy="no-referrer"
          onError={() => {
            setFailed(url);
            onImageError?.();
          }}
          alt={description}
          width="400"
          height="400"
          loading="lazy"
          decoding="async"
        />
      ) : (
        <Symbol name={fallback} />
      )}
    </div>
  );
}
export function CoverCard({ title, subtitle, image }) {
  return (
    <article className="cover-card">
      <Cover url={image} />
      <h3>{title}</h3> <p>{subtitle}</p>
    </article>
  );
}
export function TrackLine({ title, subtitle, image, number, end }) {
  return (
    <div className="track-line">
      {number && <span className="track-number">{number}</span>}{' '}
      <Cover url={image} />
      <div className="track-text">
        <h3>{title}</h3> <p>{subtitle}</p>
      </div>
      {end}
    </div>
  );
}
export function ArtistTile({ name, image, action }) {
  return (
    <article className="artist-tile">
      <Cover url={image} round />
      <div>
        <h3>{name}</h3>
        <p>Artist</p>
      </div>
      {action}
    </article>
  );
}
