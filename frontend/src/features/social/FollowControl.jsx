import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { Action } from '../../components/Action';
import { profilePath, refreshSocial, socialProblem } from './data';
export function FollowControl({ profile, viewer, own, fetching }) {
  const cache = useQueryClient();
  const [now, setNow] = useState(Date.now);
  const following = profile.social?.following;
  const mutation = useMutation({
    mutationFn: async () => {
      if (session.scope() !== viewer.scope) throw new Error('Session changed.');
      await authClient().request(
        following ? 'users_follow_destroy' : 'users_follow_update',
        { parameters: { username: profile.username } },
      );
      if (session.scope() !== viewer.scope) throw new Error('Session changed.');
      const confirmed = await authClient().request('users_retrieve', {
        parameters: { username: profile.username },
      });
      if (session.scope() !== viewer.scope) throw new Error('Session changed.');
      cache.setQueryData(
        ['social', viewer.scope, 'profile', profile.username],
        confirmed,
      );
      return confirmed;
    },
    onSettled: () => refreshSocial(cache, viewer.scope),
  });
  useEffect(() => {
    if (!mutation.error) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [mutation.error]);
  const wait =
    mutation.error?.status === 429
      ? Math.max(
          0,
          Math.ceil(
            ((mutation.error.receivedAt || 0) +
              (mutation.error.waitSeconds ?? 60) * 1000 -
              now) /
              1000,
          ),
        )
      : 0;
  if (own) return <span className="social-caption">Your public profile</span>;
  if (!viewer.signedIn)
    return (
      <Link
        className="action action-outline"
        to={`/auth/sign-in?returnTo=${encodeURIComponent(profilePath(profile.username))}`}
      >
        Sign in to follow
      </Link>
    );
  return (
    <div className="social-follow">
      <Action
        tone="outline"
        aria-label={`${mutation.isPending ? 'Updating…' : following ? 'Following' : 'Follow'} @${profile.username}`}
        aria-pressed={following === true}
        disabled={
          mutation.isPending ||
          fetching ||
          typeof following !== 'boolean' ||
          wait > 0
        }
        onClick={() => mutation.mutate()}
      >
        {mutation.isPending
          ? 'Updating…'
          : wait
            ? `Try again in ${wait}s`
            : following
              ? 'Following'
              : 'Follow'}
        <span className="visually-hidden"> @{profile.username}</span>
      </Action>
      {mutation.isError && <p role="alert">{socialProblem(mutation.error)}</p>}
      {mutation.isSuccess && (
        <p role="status">
          {following
            ? 'Following this profile.'
            : 'No longer following this profile.'}
        </p>
      )}
    </div>
  );
}
