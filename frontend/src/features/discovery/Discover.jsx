import { Link, useSearchParams } from 'react-router-dom';
import { ArtistCollection, PlaylistCollection } from './Collection';
import { Taxonomy } from './Taxonomy';
import { DiscoveryShelf } from './DiscoveryShelf';
import { useCollection } from './data';
import { useViewer } from '../track/data';
export default function Discover() {
  const [params, setParams] = useSearchParams();
  const filters = {};
  for (const name of ['genre', 'tag', 'artist'])
    if (params.get(name)) filters[name] = params.get(name).slice(0, 80);
  const mode = ['recent', 'oldest', 'popular', 'trending'].includes(
    params.get('mode'),
  )
    ? params.get('mode')
    : 'trending';
  const { signedIn, scope } = useViewer();
  const filtered = Object.keys(filters).length > 0;
  const personalized = useCollection(
    'discovery_recommendations_list',
    {},
    signedIn && !filtered,
    8,
    scope,
  );
  const publicTracks = useCollection('discovery_tracks_retrieve', {
    mode,
    ...filters,
  });
  const showPersonalized = signedIn && !filtered;
  const selected =
    showPersonalized && ![401, 403].includes(personalized.error?.status)
      ? personalized.items
      : [];
  const recommended = new Set(selected.map((track) => track.id));
  const otherTracks = publicTracks.items.filter(
    (track) => !recommended.has(track.id),
  );
  return (
    <div className="discovery-page">
      <header className="discovery-page-heading discover-heading">
        <div>
          <h1>Discover</h1>
          <p>Find your next track, artist or playlist.</p>
        </div>
        <div className="discover-links">
          <Link className="action action-outline" to="/search">
            Search the catalog
          </Link>
          {signedIn && (
            <Link className="discovery-link" to="/feed">
              Following activity
            </Link>
          )}
        </div>
      </header>
      <div className="discover-workspace">
        <div className="discover-feed">
          {showPersonalized &&
            (personalized.isPending ||
              personalized.isError ||
              selected.length > 0) && (
              <DiscoveryShelf
                title="For you"
                subtitle="From your follows and likes"
                result={{ ...personalized, items: selected }}
                personalized
              />
            )}
          <DiscoveryShelf
            title="Tracks"
            subtitle={
              ['trending', 'popular'].includes(mode)
                ? 'Public listening activity'
                : 'From the catalog'
            }
            result={{
              ...publicTracks,
              items: otherTracks.length ? otherTracks : publicTracks.items,
            }}
          >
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
          </DiscoveryShelf>
        </div>
        <div className="discover-context">
          <div className="taxonomy-pair">
            <Taxonomy kind="genre" />
            <Taxonomy kind="tag" />
          </div>
          <ArtistCollection />
        </div>
      </div>
      <PlaylistCollection />
    </div>
  );
}
