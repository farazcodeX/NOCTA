import { useCollection } from './data';
import { Link, useSearchParams } from 'react-router-dom';
import {
  TrackCollection,
  ArtistCollection,
  PlaylistCollection,
} from './Collection';
import { Taxonomy } from './Taxonomy';
export default function Discover() {
  const [params, setParams] = useSearchParams();
  const artists = useCollection('discovery_artists_list');
  const filters = {};
  for (const name of ['genre', 'tag', 'artist'])
    if (params.get(name)) filters[name] = params.get(name).slice(0, 80);
  const mode = ['recent', 'oldest', 'popular', 'trending'].includes(
    params.get('mode'),
  )
    ? params.get('mode')
    : 'trending';
  return (
    <div className="discovery-page">
      <header className="discovery-page-heading">
        <small>THE PUBLIC CATALOG</small>
        <h1>Discover your next favorite.</h1>
        <p>Explore what’s new, what’s moving, and the artists behind it.</p>
        <Link className="discovery-link" to="/search">
          Search the catalog
        </Link>
      </header>
      <div className="discovery-filters">
        <label>
          Browse order
          <select
            value={mode}
            onChange={(event) => {
              const next = new URLSearchParams(params);
              next.set('mode', event.target.value);
              setParams(next);
            }}
          >
            {['trending', 'popular', 'recent', 'oldest'].map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
        </label>
        {Object.entries(filters).map(([name, value]) => (
          <button
            className="taxonomy-chip"
            key={name}
            onClick={() => {
              const next = new URLSearchParams(params);
              next.delete(name);
              setParams(next);
            }}
          >
            Clear {name}
            {name !== 'artist' ? `: ${value}` : ''} ×
          </button>
        ))}
      </div>
      <TrackCollection
        title="Tracks"
        mode={mode}
        filters={filters}
        artists={artists.items}
      />
      <div className="taxonomy-pair">
        <Taxonomy kind="genre" />
        <Taxonomy kind="tag" />
      </div>
      <ArtistCollection />
      <PlaylistCollection />
    </div>
  );
}
