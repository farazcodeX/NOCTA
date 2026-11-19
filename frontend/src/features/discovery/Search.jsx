import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { SearchField } from '../../components/Fields';
import { Action } from '../../components/Action';
import { CollectionState, SearchResult } from './Collection';
import { Taxonomy } from './Taxonomy';
import {
  categories,
  orders,
  queryProblem,
  searchState,
  useCollection,
} from './data';
export default function Search() {
  const [params, setParams] = useSearchParams();
  const state = searchState(params);
  const [draft, setDraft] = useState(state.q);
  const [previousQuery, setPreviousQuery] = useState(state.q);
  if (previousQuery !== state.q) {
    setPreviousQuery(state.q);
    setDraft(state.q);
  }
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
  return (
    <div className="discovery-page search-page">
      <header className="discovery-page-heading">
        <small>FIND YOUR SOUND</small>
        <h1>Search NOCTA</h1>
        <p>Tracks, artists, profiles and public playlists.</p>
      </header>
      <form className="catalog-search material" role="search" onSubmit={submit}>
        <SearchField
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
      <section
        className="content-section discovery-section"
        aria-label="Search results"
      >
        <div className="section-heading">
          <h2>Search results</h2>
          <p role="status">
            {!problem && result.isFetching
              ? 'Searching…'
              : !problem && result.data
                ? `${result.data.pages[0].count} results`
                : ''}
          </p>
        </div>
        {problem ? (
          <p className="search-guidance">{problem}</p>
        ) : (
          <CollectionState result={result} label="Results">
            <div className="search-result-list">
              {result.items.map((item) => (
                <SearchResult
                  key={`${item.kind}:${item.entity_id}`}
                  result={item}
                />
              ))}
            </div>
          </CollectionState>
        )}
      </section>
    </div>
  );
}
