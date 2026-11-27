import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Action } from '../../components/Action';
import { SurfaceDialog } from '../../components/SurfaceDialog';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { CollectionState } from '../discovery/Collection';
import { historyOperation } from '../playback/history';
import { LibraryTrack } from './LibraryTrack';
import { libraryKey, message, useLibraryCollection } from './data';

export function RecentlyPlayed({ scope }) {
  const result = useLibraryCollection(historyOperation, scope);
  const cache = useQueryClient();
  const [confirm, setConfirm] = useState(false);
  const [pending, setPending] = useState(false);
  const [feedback, setFeedback] = useState('');
  const [failure, setFailure] = useState('');
  const writing = useRef(false);
  const heading = useRef(null);
  useEffect(() => {
    if (feedback) heading.current?.focus();
  }, [feedback]);
  const date = new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  });

  async function remove(id) {
    if (writing.current || session.scope() !== scope) return;
    writing.current = true;
    setPending(true);
    setFeedback('');
    setFailure('');
    const queryKey = [...libraryKey(scope), historyOperation];
    try {
      await authClient().request(
        id ? 'me_recently_played_destroy' : 'me_recently_played_clear',
        id ? { parameters: { id } } : {},
      );
      if (session.scope() !== scope) return;
      await cache.cancelQueries({ queryKey });
      if (session.scope() !== scope) return;
      cache.setQueriesData(
        { queryKey },
        (data) =>
          data && {
            ...data,
            pages: data.pages.map((page) => ({
              ...page,
              results: id
                ? page.results.filter((entry) => entry.track?.id !== id)
                : [],
            })),
          },
      );
      setConfirm(false);
      setFeedback(
        id ? 'Track removed from history.' : 'Listening history cleared.',
      );
      await cache.invalidateQueries({ queryKey });
    } catch (error) {
      setFailure(message(error));
    } finally {
      writing.current = false;
      setPending(false);
    }
  }

  return (
    <section className="content-section" aria-labelledby="recently-played">
      <div className="section-heading">
        <h2 id="recently-played" tabIndex={-1} ref={heading}>
          Recently Played
        </h2>
        <Action
          tone="subtle"
          disabled={pending || !result.isSuccess}
          onClick={() => setConfirm(true)}
        >
          Clear listening history
        </Action>
      </div>
      <p role="status">{feedback}</p>
      {failure && !confirm && <p role="alert">{failure}</p>}
      <CollectionState
        result={result}
        label="Recently Played"
        emptyMessage="Tracks you listen to will appear here."
      >
        <ol className="library-tracks">
          {result.items.map((entry, index) => (
            <LibraryTrack
              key={entry.track.id}
              track={entry.track}
              index={index}
            >
              <time dateTime={entry.last_played_at} className="library-caption">
                {date.format(new Date(entry.last_played_at))}
              </time>
              <Action
                tone="subtle"
                aria-label={`Remove ${entry.track.title} from history`}
                disabled={pending}
                onClick={() => void remove(entry.track.id)}
              >
                Remove
              </Action>
            </LibraryTrack>
          ))}
        </ol>
      </CollectionState>
      {confirm && (
        <SurfaceDialog
          visible
          heading="Clear listening history?"
          dismiss={() => !pending && setConfirm(false)}
        >
          <p>Remove all tracks from Recently Played?</p>
          {failure && <p role="alert">{failure}</p>}
          <div className="library-toolbar">
            <Action
              tone="subtle"
              disabled={pending}
              onClick={() => setConfirm(false)}
            >
              Cancel
            </Action>
            <Action disabled={pending} onClick={() => void remove()}>
              {pending ? 'Clearing…' : 'Clear history'}
            </Action>
          </div>
        </SurfaceDialog>
      )}
    </section>
  );
}
