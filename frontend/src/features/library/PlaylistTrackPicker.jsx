import { useEffect, useRef, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Action } from '../../components/Action';
import { SearchField } from '../../components/Fields';
import { TrackLine } from '../../components/Media';
import { Placeholder } from '../../components/Notice';
import { SurfaceDialog } from '../../components/SurfaceDialog';
import { CollectionState, imageUrl } from '../discovery/Collection';
import { queryProblem, useCollection } from '../discovery/data';
import { editItem, message } from './data';

function addFeedback(error) {
  if (error.status === 409)
    return 'This playlist changed while the picker was open. Review the refreshed tracks and try again.';
  if (error.status === 400) {
    if (error.details?.track?.includes?.('Duplicate playlist track'))
      return 'That track is already in this playlist.';
    if (error.details?.tracks?.includes?.('One or more tracks are unavailable'))
      return 'That track is no longer available to add.';
  }
  return message(error);
}

export function PlaylistTrackPicker({ playlist, scope, visible, dismiss }) {
  const cache = useQueryClient();
  const input = useRef(null);
  const [draft, setDraft] = useState('');
  const [query, setQuery] = useState('');
  const term = draft
    .normalize('NFKC')
    .trim()
    .replace(/\s+/g, ' ')
    .toLowerCase();
  const waiting = term !== query;
  const problem = term ? queryProblem(term) : null;
  const result = useCollection(
    query ? 'search_list' : 'discovery_tracks_retrieve',
    query ? { q: query, type: 'track' } : { mode: 'recent' },
    visible && !problem && !waiting,
  );
  const mutation = useMutation({
    retry: false,
    mutationFn: ({ id }) =>
      editItem({
        cache,
        scope,
        playlist,
        operation: 'playlists_items_create',
        track: id,
      }),
    onSuccess: () => input.current?.focus(),
  });
  const members = new Set(playlist.tracks);

  useEffect(() => {
    if (visible) input.current?.focus();
  }, [visible]);
  useEffect(() => {
    if (!visible || !waiting || problem) return;
    const timer = setTimeout(() => setQuery(term), 300);
    return () => clearTimeout(timer);
  }, [term, visible, waiting, problem]);

  return (
    <SurfaceDialog
      heading="Add tracks"
      visible={visible}
      dismiss={mutation.isPending ? () => {} : dismiss}
    >
      {visible && (
        <>
          <p className="library-caption playlist-add-target">
            {playlist.title}
          </p>
          <form
            role="search"
            aria-label="Playlist track search"
            onSubmit={(event) => {
              event.preventDefault();
              if (!problem) setQuery(term);
            }}
          >
            <SearchField
              ref={input}
              label="Search playable tracks"
              placeholder="Search playable tracks"
              maxLength={200}
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key !== 'Escape' || event.nativeEvent.isComposing)
                  return;
                // The native search input otherwise consumes Escape to clear its text.
                event.preventDefault();
                if (!mutation.isPending) dismiss();
              }}
            />
          </form>
          <p className="playlist-add-feedback" role="status">
            {mutation.isPending
              ? `Adding ${mutation.variables.title}…`
              : mutation.isSuccess
                ? `Added ${mutation.variables.title} to this playlist.`
                : ''}
          </p>
          {mutation.isError && (
            <p role="alert">{addFeedback(mutation.error)}</p>
          )}
          {problem ? (
            <p role="status">{problem}</p>
          ) : waiting ? (
            <Placeholder label="Searching tracks" />
          ) : (
            <CollectionState
              result={result}
              label={query ? 'Matching tracks' : 'Recent tracks'}
              emptyMessage={
                query
                  ? 'Try another title or artist.'
                  : 'Search the catalog for tracks to add.'
              }
            >
              <ul
                className="playlist-add-results"
                aria-label={query ? 'Matching tracks' : 'Recent tracks'}
              >
                {result.items.map((track) => {
                  const id = query ? track.entity_id : track.id;
                  const title = query ? track.label : track.title;
                  const byline = query
                    ? track.byline
                    : track.artist_details
                        ?.map((artist) => artist.name)
                        .join(', ');
                  return (
                    <li key={id}>
                      <TrackLine
                        title={title}
                        subtitle={byline}
                        image={imageUrl(
                          query ? track.image_url : track.artwork_url,
                        )}
                      />
                      {members.has(id) ? (
                        <span className="library-caption">Already added</span>
                      ) : (
                        <Action
                          tone="outline"
                          aria-label={`Add ${title}`}
                          aria-disabled={mutation.isPending || undefined}
                          onClick={() => {
                            if (!mutation.isPending)
                              mutation.mutate({ id, title });
                          }}
                        >
                          Add
                        </Action>
                      )}
                    </li>
                  );
                })}
              </ul>
            </CollectionState>
          )}
        </>
      )}
    </SurfaceDialog>
  );
}
