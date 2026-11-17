import { useEffect, useRef } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { BlankState, Placeholder } from '../../components/Notice';
import { validId, dateLabel } from '../track/data';
export function LinkedComment({ scope }) {
  const anchor = useRef(null);
  const [params] = useSearchParams();
  const id = params.get('comment');
  const result = useQuery({
    queryKey: ['linked-comment', scope, id],
    enabled: validId(id),
    retry: false,
    queryFn: ({ signal }) =>
      authClient().request('comments_retrieve', { parameters: { id }, signal }),
  });
  useEffect(() => {
    if (result.data)
      anchor.current?.scrollIntoView({ block: 'center', behavior: 'instant' });
  }, [result.data]);
  if (!validId(id)) return null;
  if (result.isPending) return <Placeholder label="Loading linked comment" />;
  if (result.isError)
    return (
      <BlankState
        heading="Comment unavailable"
        error
        onRetry={
          result.error?.status === 404 ? undefined : () => result.refetch()
        }
      >
        This comment may have been removed or is temporarily unavailable.
      </BlankState>
    );
  return (
    <section
      ref={anchor}
      className="notification-feedback"
      aria-label="Linked comment"
    >
      <h3>Linked comment</h3>
      <p>
        <Link to={`/profiles/${encodeURIComponent(result.data.author)}`}>
          @{result.data.author}
        </Link>
      </p>
      <p>{result.data.body}</p>
      <time dateTime={result.data.created_at}>
        {dateLabel(result.data.created_at)}
      </time>
    </section>
  );
}
