import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { SearchField } from '../../components/Fields';
import { Action } from '../../components/Action';
import { CollectionState, SearchResult } from './Collection';
import { DiscoveryShelf } from './DiscoveryShelf';
import './search.css';
import { Taxonomy } from './Taxonomy';
import {
  categories,
  orders,
  queryProblem,
  searchState,
  useCollection,
} from './data';
const groupNames = {
  track: 'Tracks',
  artist: 'Artists',
  profile: 'Profiles',
  playlist: 'Playlists',
};

function Explore() {
  const recent = useCollection(
    'discovery_tracks_retrieve',
    { mode: 'recent' },
    true,
    6,
  );
  return (
    <div className="search-explore">
      {(recent.isPending || recent.isError || recent.items.length > 0) && (
        <DiscoveryShelf
          title="Recently released"
          subtitle="Latest in the catalog"
          result={recent}
        />
      )}
      <div className="taxonomy-pair search-topics">
        <Taxonomy kind="genre" hideEmpty />
        <Taxonomy kind="tag" hideEmpty />
      </div>
    </div>
  );
}

export default function Search() {
  const [params, setParams] = useSearchParams();
  const state = searchState(params);
  const [draft, setDraft] = useState(state.q);
  const [previousQuery, setPreviousQuery] = useState(state.q);
  if (previousQuery !== state.q) {
    setPreviousQuery(state.q);
    setDraft(state.q);
  }
  const input = useRef(null);
  const results = useRef(null);
  const timer = useRef(null);
  const urlQuery = state.q;
  useEffect(() => {
    clearTimeout(timer.current);
  }, [urlQuery]);
  useEffect(() => () => clearTimeout(timer.current), []);
  function update(patch, replace = false) {
    clearTimeout(timer.current);
    const next = { ...state, q: draft, ...patch };
    if (next.type !== 'track') {
      delete next.genre;
      delete next.tag;
      next.ordering = 'relevance';
    }
    const query = new URLSearchParams();
    for (const [name, value] of Object.entries(next))
      if (value && !(name === 'ordering' && value === 'relevance'))
        query.set(name, value);
    // Later edits must read the committed category and query, not an older render.
    if (query.toString() !== params.toString())
      setParams(query, { replace, flushSync: true });
  }
  const problem = queryProblem(state.q);
  const result = useCollection('search_list', state, !problem);
  function change(value) {
    setDraft(value);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => update({ q: value }), 300);
  }
  function submit(event) {
    event.preventDefault();
    clearTimeout(timer.current);
    update({ q: draft });
  }
  const current = state.q === draft;
  const groups = new Map();
  for (const item of result.items) {
    if (!groups.has(item.kind)) groups.set(item.kind, []);
    groups.get(item.kind).push(item);
  }
  function navigateMatches(event) {
    if (
      event.altKey ||
      event.metaKey ||
      event.ctrlKey ||
      event.nativeEvent.isComposing
    )
      return;
    const links = Array.from(
      results.current?.querySelectorAll('a.search-result') ?? [],
    );
    const index = links.indexOf(event.target);
    if (event.key === 'Escape') {
      if (index >= 0) {
        event.preventDefault();
        input.current?.focus();
      } else if (event.target === input.current) {
        event.preventDefault();
        setDraft('');
        update({ q: '' });
      }
    } else if (
      (index >= 0 || event.target === input.current) &&
      links.length &&
      current
    ) {
      if (event.key === 'ArrowDown') {
        event.preventDefault();
        links[Math.min(index + 1, links.length - 1)].focus();
      } else if (event.key === 'ArrowUp' && index >= 0) {
        event.preventDefault();
        (links[index - 1] || input.current).focus();
      }
    }
  }
  return (
    <div className="discovery-page search-page" onKeyDown={navigateMatches}>
      <div className="search-console">
        <header className="discovery-page-heading">
          <h1>Search NOCTA</h1>
          <p>Find tracks, artists and public playlists.</p>
        </header>
        <form
          className="catalog-search material"
          role="search"
          onSubmit={submit}
        >
          <SearchField
            aria-describedby="search-keyboard-help"
            ref={input}
            label="Search catalog"
            value={draft}
            maxLength={200}
            onChange={(event) => change(event.target.value)}
            autoComplete="off"
            enterKeyHint="search"
          />
          <button
            className="action action-subtle"
            type="button"
            disabled={!draft}
            onClick={() => {
              clearTimeout(timer.current);
              setDraft('');
              update({ q: '' });
            }}
          >
            Clear
          </button>
          <Action type="submit">Search</Action>
          <span id="search-keyboard-help" className="visually-hidden">
            Use the down arrow to browse matching results. Escape returns to
            search.
          </span>
        </form>
        <div
          className="search-categories"
          role="group"
          aria-label="Search categories"
        >
          {categories.map((type) => (
            <button
              key={type}
              className="taxonomy-chip"
              aria-pressed={state.type === type}
              onClick={() => {
                clearTimeout(timer.current);
                update({ type, q: draft });
              }}
            >
              {type === 'all'
                ? 'All results'
                : `${type[0].toUpperCase()}${type.slice(1)}s`}
            </button>
          ))}
        </div>
      </div>
      {state.type === 'track' && (
        <>
          <div className="discovery-filters">
            <label>
              Sort results
              <select
                value={state.ordering}
                onChange={(event) => update({ ordering: event.target.value })}
              >
                {orders.map((order) => (
                  <option key={order}>{order}</option>
                ))}
              </select>
            </label>
            {['genre', 'tag'].map(
              (name) =>
                state[name] && (
                  <button
                    className="taxonomy-chip"
                    key={name}
                    onClick={() => update({ [name]: '' })}
                  >
                    Clear {name}: {state[name]} ×
                  </button>
                ),
            )}
          </div>
          <details className="search-filter-panel">
            <summary>Filter tracks by genre or tag</summary>
            <div className="taxonomy-pair">
              <Taxonomy
                kind="genre"
                active={state.genre}
                onSelect={(genre) => update({ genre })}
              />
              <Taxonomy
                kind="tag"
                active={state.tag}
                onSelect={(tag) => update({ tag })}
              />
            </div>
          </details>
        </>
      )}
      {!draft.trim() && state.type === 'all' && <Explore />}
      <section
        ref={results}
        className="content-section discovery-section"
        aria-label="Search results"
      >
        <div className="section-heading">
          {draft.trim() && <h2>Search results</h2>}
          <p role="status">
            {!current || (!problem && result.isFetching)
              ? 'Searching…'
              : !problem && result.data
                ? `${result.data.pages[0].count} results`
                : ''}
          </p>
        </div>
        {!current ? null : problem ? (
          <p className="search-guidance">{problem}</p>
        ) : (
          <CollectionState
            result={result}
            label="Results"
            emptyMessage="Try a different title, artist name or category."
          >
            <div className="match-groups">
              {Array.from(groups, ([kind, items]) => (
                <section
                  className="match-group"
                  key={kind}
                  aria-label={groupNames[kind]}
                >
                  <h3>{groupNames[kind]}</h3>
                  <ul className="search-result-list">
                    {items.map((item) => (
                      <li key={item.entity_id}>
                        <SearchResult result={item} />
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          </CollectionState>
        )}
      </section>
    </div>
  );
}
