import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  TrackCollection,
  imageUrl,
  artworkStyle,
  ArtistCollection,
  PlaylistCollection,
} from '../discovery/Collection';
import { Taxonomy } from '../discovery/Taxonomy';
import { useCollection } from '../discovery/data';
import { Cover } from '../../components/Media';
import { PlayTrack, QueueTrack } from '../playback/Controls';

export default function Welcome() {
  const latest = useCollection(
    'discovery_tracks_retrieve',
    { mode: 'recent' },
    true,
    6,
  );
  const [failedCovers, setFailedCovers] = useState([]);
  const lead =
    latest.items.find(
      (track) =>
        imageUrl(track.artwork_url) &&
        !failedCovers.includes(track.artwork_url),
    ) || latest.items[0];
  const art = failedCovers.includes(lead?.artwork_url)
    ? undefined
    : imageUrl(lead?.artwork_url);

  return (
    <div className="discovery-page home-listening">
      <header className="home-top">
        <h1>Home</h1>
        <Link className="discovery-link" to="/account">
          Account
        </Link>
      </header>
      <section
        style={artworkStyle(art)}
        className="release-feature catalog-atmosphere"
        aria-label="Release spotlight"
      >
        <div className="release-identity">
          {lead ? (
            <>
              <p className="release-caption">Release spotlight</p>
              <h2>
                <Link to={'/track/' + lead.id} state={{ returnTo: '/' }}>
                  {lead.title}
                </Link>
              </h2>
              <p>
                {lead.artist_details?.map((person) => person.name).join(', ') ||
                  lead.genre}
              </p>
              <div className="release-actions">
                <PlayTrack track={lead} />
                <QueueTrack track={lead} />
              </div>
            </>
          ) : (
            <h2>
              {latest.isPending
                ? 'Loading latest release…'
                : 'Explore the catalog'}
            </h2>
          )}
          <Link className="discovery-link" to="/discover">
            Explore music
          </Link>
        </div>
        {lead && (
          <Link
            className="release-cover"
            aria-label={'View ' + lead.title}
            to={'/track/' + lead.id}
            state={{ returnTo: '/' }}
          >
            <Cover
              url={art}
              onImageError={() =>
                setFailedCovers((covers) => [...covers, lead.artwork_url])
              }
            />
          </Link>
        )}
      </section>
      <div className="home-collections">
        <div className="home-music">
          <TrackCollection title="Trending now" mode="trending" pageSize={6} />
          <TrackCollection
            title="New releases"
            mode="recent"
            pageSize={6}
            row
          />

          <TrackCollection title="Popular tracks" mode="popular" pageSize={6} />
        </div>
        <div className="home-context">
          <Taxonomy kind="genre" hideEmpty />
          <ArtistCollection />
        </div>
      </div>
      <PlaylistCollection />
    </div>
  );
}
