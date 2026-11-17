import { Link } from 'react-router-dom';
import { CollectionState } from '../discovery/Collection';
import { dateLabel } from '../track/data';
import { profilePath } from './data';
const verbs = {
  like: 'liked',
  repost: 'reposted',
  comment: 'commented on',
  publish_track: 'published',
  publish_playlist: 'published a playlist',
};
export function ActivityList({ result, label = 'Activity' }) {
  return (
    <CollectionState
      result={result}
      label={label}
      emptyMessage="Public music activity will appear here when it is available."
    >
      <ol className="social-activity">
        {result.items.map((event) => (
          <li key={event.id}>
            <article>
              <p>
                <Link to={profilePath(event.actor_name)}>
                  @{event.actor_name}
                </Link>{' '}
                <span>{verbs[event.kind] ?? 'shared'}</span>
              </p>
              {event.track ? (
                <Link
                  className="social-event-title"
                  to={`/track/${event.track}`}
                >
                  {event.track_title}
                </Link>
              ) : event.playlist ? (
                <Link
                  className="social-event-title"
                  to={`/playlists/${event.playlist}`}
                >
                  {event.playlist_title}
                </Link>
              ) : null}
              {dateLabel(event.created_at) && (
                <time dateTime={event.created_at}>
                  {dateLabel(event.created_at)}
                </time>
              )}
            </article>
          </li>
        ))}
      </ol>
    </CollectionState>
  );
}
