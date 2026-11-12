import { Link } from 'react-router-dom';
import { CollectionState } from './Collection';
import { useCollection } from './data';
export function Taxonomy({ kind, active, onSelect }) {
  const result = useCollection('discovery_taxonomy_list', { kind });
  return (
    <section
      className="taxonomy"
      aria-label={kind === 'genre' ? 'Genres' : 'Tags'}
    >
      <h2>{kind === 'genre' ? 'Explore genres' : 'Explore tags'}</h2>
      <CollectionState
        result={result}
        label={kind === 'genre' ? 'Genres' : 'Tags'}
      >
        <div className="taxonomy-options">
          {result.items.map((item) =>
            onSelect ? (
              <button
                key={item.name}
                className="taxonomy-chip"
                aria-pressed={active === item.name}
                onClick={() => onSelect(active === item.name ? '' : item.name)}
              >
                {item.name}
                <span>{item.tracks}</span>
              </button>
            ) : (
              <Link
                className="taxonomy-chip"
                key={item.name}
                to={`/discover?${kind}=${encodeURIComponent(item.name)}`}
              >
                {item.name}
                <span>{item.tracks}</span>
              </Link>
            ),
          )}
        </div>
      </CollectionState>
    </section>
  );
}
