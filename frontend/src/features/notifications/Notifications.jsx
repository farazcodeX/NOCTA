import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import {
  Link,
  useLocation,
  useNavigate,
  useSearchParams,
} from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { Cover } from '../../components/Media';
import { Action } from '../../components/Action';
import { CollectionState, imageUrl } from '../discovery/Collection';
import { useViewer, dateLabel } from '../track/data';
import { session } from '../../authentication/session';
import {
  notificationDestination,
  notificationKey,
  notificationVerbs,
  useNotificationRead,
  useNotifications,
  useUnreadCount,
} from './data';
import '../../styles/notifications.css';
function NotificationRow({ item, busy, read, open }) {
  const destination = notificationDestination(item);
  return (
    <li className="notification-row" data-unread={!item.read_at}>
      <Cover
        url={imageUrl(item.actor_avatar_url)}
        description={`Avatar for @${item.actor_name}`}
        round
        fallback="person"
      />
      <div className="notification-copy">
        <p>
          <Link to={`/profiles/${encodeURIComponent(item.actor_name)}`}>
            {item.actor_display_name || item.actor_name}
          </Link>{' '}
          <span>
            {notificationVerbs[item.kind] || 'shared music with you'}.
          </span>
        </p>
        <Link
          className="notification-target"
          to={destination}
          aria-disabled={(busy && !item.read_at) || undefined}
          onClick={(event) => {
            if (
              event.button !== 0 ||
              event.metaKey ||
              event.ctrlKey ||
              event.shiftKey ||
              event.altKey
            ) {
              if (!busy || item.read_at) void read(item, false);
              return;
            }
            event.preventDefault();
            if (!busy || item.read_at) void open(item, destination);
          }}
        >
          {item.target_title || `View @${item.actor_name}'s profile`}
        </Link>
        <div className="notification-meta">
          <time dateTime={item.created_at}>{dateLabel(item.created_at)}</time>
          <span>{item.read_at ? 'Read' : 'Unread'}</span>
        </div>
        {!item.read_at && (
          <Action
            tone="outline"
            disabled={busy}
            onClick={() => read(item, false)}
            aria-label={`Mark as read: notification from @${item.actor_name}`}
          >
            Mark as read
          </Action>
        )}
      </div>
      {(item.track || item.playlist) && (
        <Cover
          url={imageUrl(item.artwork_url)}
          description={`Artwork for ${item.target_title || 'music'}`}
        />
      )}
    </li>
  );
}
function Center({ viewer }) {
  const [params, setParams] = useSearchParams();
  const status = ['unread', 'read'].includes(params.get('status'))
    ? params.get('status')
    : 'all';
  const category = ['social', 'music'].includes(params.get('category'))
    ? params.get('category')
    : 'all';
  const count = useUnreadCount();
  const result = useNotifications(viewer.scope, status, category);
  const mutation = useNotificationRead(viewer.scope);
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (mutation.error?.status !== 429) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [mutation.error]);
  const cooling =
    mutation.error?.status === 429 &&
    now <
      (mutation.error.receivedAt || mutation.submittedAt) +
        (mutation.error.waitSeconds ?? 60) * 1000;
  function problem(error) {
    if (error?.status === 429)
      return 'Too many requests. Please wait before trying again.';
    if (error?.status === 403)
      return 'This action is not permitted for this account.';
    if (error?.status === 401)
      return 'Your session ended. Sign in again to continue.';
    return 'The change was not confirmed. Check your connection and try again.';
  }
  const cache = useQueryClient();
  const navigate = useNavigate();
  const { key } = useLocation();
  const visit = useRef(null);
  useLayoutEffect(() => {
    visit.current = {};
    return () => {
      visit.current = null;
    };
  }, [key]);
  const lock = useRef(false);
  const [notice, setNotice] = useState('');
  const version = useRef(count.dataUpdatedAt);
  useEffect(() => {
    if (version.current && version.current !== count.dataUpdatedAt)
      void cache.invalidateQueries(
        {
          queryKey: [...notificationKey(viewer.scope), 'list'],
        },
        { cancelRefetch: false },
      );
    version.current = count.dataUpdatedAt;
  }, [cache, count.dataUpdatedAt, viewer.scope]);
  async function read(item, opening) {
    if (item.read_at) return true;
    if (lock.current || cooling) return false;
    lock.current = true;
    setNotice('');
    try {
      await mutation.mutateAsync({ id: item.id });
      if (!opening) setNotice('Notification marked as read.');
      return session.scope() === viewer.scope;
    } catch (error) {
      setNotice(
        error?.status === 404
          ? 'This notification is no longer available. The list has been refreshed.'
          : problem(error),
      );
      return false;
    } finally {
      lock.current = false;
    }
  }
  async function open(item, destination) {
    const origin = visit.current;
    if ((await read(item, true)) && origin && visit.current === origin)
      navigate(destination);
  }
  async function readAll() {
    if (lock.current || cooling || !count.data?.as_of) return;
    lock.current = true;
    setNotice('');
    try {
      await mutation.mutateAsync({ before: count.data.as_of });
      setNotice(
        'Notifications through this visit marked as read. New arrivals remain unread.',
      );
    } catch (error) {
      setNotice(problem(error));
    } finally {
      lock.current = false;
    }
  }
  function filter(name, value) {
    const next = new URLSearchParams(params);
    if (value === 'all') next.delete(name);
    else next.set(name, value);
    setParams(next);
  }
  return (
    <div className="notification-page">
      <header className="notification-heading">
        <div>
          <p className="muted">Your music, connected</p>
          <h1>Notifications</h1>
          <p className="muted">New music and the people listening.</p>
        </div>
        <Action
          tone="outline"
          disabled={
            mutation.isPending ||
            cooling ||
            result.isFetching ||
            !count.data?.count ||
            !count.data?.as_of
          }
          onClick={readAll}
        >
          Mark all as read
        </Action>
      </header>
      <div className="notification-summary">
        <p aria-live="polite">
          {count.isError
            ? 'Unread count unavailable'
            : `${count.data?.count ?? '…'} unread`}
        </p>
        <Link className="discovery-link" to="/feed">
          Following activity
        </Link>
      </div>
      <div className="notification-filters">
        <label>
          Show
          <select
            value={status}
            onChange={(event) => filter('status', event.target.value)}
          >
            <option value="all">All notifications</option>
            <option value="unread">Unread</option>
            <option value="read">Read</option>
          </select>
        </label>
        <label>
          Category
          <select
            value={category}
            onChange={(event) => filter('category', event.target.value)}
          >
            <option value="all">All activity</option>
            <option value="social">Social</option>
            <option value="music">Music</option>
          </select>
        </label>
      </div>
      {notice && (
        <p
          role={mutation.isError ? 'alert' : 'status'}
          className="notification-feedback"
        >
          {notice}
        </p>
      )}
      <CollectionState
        result={result}
        label="Notifications"
        emptyMessage="You’re all caught up. New music and interactions will appear here."
      >
        <ol className="notification-list" aria-label="Notifications">
          {result.items.map((item) => (
            <NotificationRow
              key={item.id}
              item={item}
              busy={mutation.isPending || cooling}
              read={read}
              open={open}
            />
          ))}
        </ol>
      </CollectionState>
    </div>
  );
}
export default function Notifications() {
  const viewer = useViewer();
  return <Center key={viewer.scope} viewer={viewer} />;
}
