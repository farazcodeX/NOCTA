import { Link } from 'react-router-dom';
import {
  TrackCollection,
  ArtistCollection,
  PlaylistCollection,
} from '../discovery/Collection';
import { Taxonomy } from '../discovery/Taxonomy';
import { useCollection } from '../discovery/data';
export default function Welcome() {
  const artists = useCollection('discovery_artists_list');
  return (
    <div className="discovery-page">
      <div className="home-top">
        <h1>
          <span className="desktop-only">Good evening</span>
          <span className="phone-only">Home</span>
        </h1>
        <Link className="discovery-link" to="/account">
          Account
        </Link>
      </div>
      <section className="welcome-feature discovery-intro">
        <small>NOCTA · MUSIC FIRST</small>
        <h2>
          Your sound.
          <br />
          Your space.
        </h2>
        <p>Explore the public catalog. Find what moves you.</p>
        <Link className="action action-accent" to="/discover">
          Explore music
        </Link>
      </section>
      <TrackCollection
        title="Trending now"
        mode="trending"
        pageSize={6}
        artists={artists.items}
      />
      <TrackCollection
        title="New releases"
        mode="recent"
        pageSize={6}
        row
        artists={artists.items}
      />
      <Taxonomy kind="genre" />
      <TrackCollection
        title="Popular tracks"
        mode="popular"
        pageSize={6}
        artists={artists.items}
      />
      <ArtistCollection />
      <PlaylistCollection />
    </div>
  );
}
