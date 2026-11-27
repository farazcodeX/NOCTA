import { ReportAction } from '../safety/ReportAction';
import {
  Link,
  matchPath,
  useLocation,
  useParams,
  useSearchParams,
} from 'react-router-dom';
import { safeDestination } from '../../authentication/client';
import { PlayTrack } from '../playback/Controls';
import { ArtistHighlights } from './ArtistHighlights';
import { useAccount } from '../../authentication/useAccount';
import { Cover } from '../../components/Media';
import { BlankState, Placeholder } from '../../components/Notice';
import {
  artworkStyle,
  CollectionState,
  imageUrl,
} from '../discovery/Collection';
import { LibraryTrack } from '../library/LibraryTrack';
import { useViewer } from '../track/data';
import { FollowControl } from './FollowControl';
import { ActivityList } from './ActivityList';
import {
  profileName,
  profilePath,
  useProfile,
  useArtistHighlights,
  useSocialCollection,
  validUsername,
} from './data';
import '../../styles/social.css';
const sections = [
  'overview',
  'uploads',
  'credits',
  'followers',
  'following',
  'activity',
];
export function ProfileLink({ profile }) {
  return (
    <Link className="social-person" to={profilePath(profile.username)}>
      <Cover
        url={imageUrl(profile.avatar_url)}
        description={`Avatar for @${profile.username}`}
        round
        fallback="person"
      />
      <span>
        <strong>{profileName(profile)}</strong>
        <small>@{profile.username}</small>
        {profile.biography && (
          <span className="social-person-bio">{profile.biography}</span>
        )}
      </span>
    </Link>
  );
}
function ProfileSection({ profile, section, scope }) {
  const operation =
    section === 'uploads'
      ? 'users_tracks_list'
      : section === 'credits'
        ? 'tracks_list'
        : section === 'activity'
          ? 'users_activity_list'
          : section === 'followers'
            ? 'users_followers_list'
            : 'users_following_list';
  const parameters =
    section === 'credits' ? {} : { username: profile.username };
  const query =
    section === 'credits'
      ? { artists: profile.id, status: 'published', visibility: 'public' }
      : section === 'uploads'
        ? { status: 'published', visibility: 'public' }
        : {};
  const result = useSocialCollection(operation, scope, parameters, query);
  const title =
    section === 'uploads'
      ? 'Uploads'
      : section === 'credits'
        ? 'Credited tracks'
        : section === 'followers'
          ? 'Followers'
          : section === 'following'
            ? 'Following'
            : 'Activity';
  if (section === 'activity')
    return (
      <section className="content-section" aria-label="Profile activity">
        <h2>Activity</h2>
        <ActivityList result={result} />
      </section>
    );
  const music = section === 'uploads' || section === 'credits';
  return (
    <section
      className="content-section"
      aria-labelledby="profile-section-title"
    >
      <h2 id="profile-section-title">{title}</h2>
      {music && (
        <p className="social-caption">
          {section === 'uploads'
            ? 'Public releases uploaded by this profile.'
            : 'Public releases that credit this profile.'}
        </p>
      )}
      <CollectionState
        result={result}
        label={title}
        emptyMessage={
          music
            ? 'No public music is available in this collection yet.'
            : 'No public profiles to show here yet.'
        }
      >
        {music ? (
          <ol className="library-tracks">
            {result.items.map((track, index) => (
              <LibraryTrack key={track.id} track={track} index={index} />
            ))}
          </ol>
        ) : (
          <ul className="social-people">
            {result.items.map((person) => (
              <li key={person.id}>
                <ProfileLink profile={person} />
              </li>
            ))}
          </ul>
        )}
      </CollectionState>
    </section>
  );
}
function ProfileContents({ username, viewer }) {
  const detail = useProfile(username, viewer.scope);
  const account = useAccount();
  const { state } = useLocation();
  const highlights = useArtistHighlights(
    username,
    detail.isSuccess && !detail.data.private,
  );
  const back = safeDestination(state?.returnTo);
  const backPath = back.split(/[?#]/)[0];
  const fromArtist = Boolean(matchPath('/profiles/:username', backPath));
  const fromSearch = backPath === '/search';
  const fromDiscovery = backPath === '/discover';
  const [params] = useSearchParams();
  const section = sections.includes(params.get('section'))
    ? params.get('section')
    : 'overview';
  if (!validUsername(username))
    return (
      <BlankState heading="Profile unavailable">
        Check the profile link.
      </BlankState>
    );
  if (detail.isPending)
    return (
      <div className="social-loading">
        <Placeholder kind="card" label="Loading profile image" />
        <Placeholder label="Loading profile" />
      </div>
    );
  if (detail.isError)
    return (
      <BlankState
        error
        heading="Profile unavailable"
        onRetry={
          detail.error?.status === 404 ? undefined : () => detail.refetch()
        }
      >
        This profile may be private, inactive, or temporarily unavailable.
      </BlankState>
    );
  const profile = detail.data;
  const own = viewer.signedIn && account.data?.id === profile.id;
  const artwork = imageUrl(profile.avatar_url);
  const lead = !highlights.isError && highlights.data?.tracks[0];
  return (
    <div className="social-page">
      <Link
        className="discovery-link"
        to={fromArtist || fromDiscovery || fromSearch ? back : '/discover'}
      >
        {fromArtist
          ? 'Back to artist'
          : fromSearch
            ? 'Back to Search'
            : 'Back to Discover'}
      </Link>
      <header
        style={artworkStyle(!profile.private && artwork)}
        className={`catalog-atmosphere social-profile-hero ${artwork ? 'artist-has-portrait' : ''}`}
      >
        <Cover
          url={artwork}
          description={`Avatar for @${profile.username}`}
          fallback="person"
        />
        <div className="social-identity">
          <p className="social-caption">@{profile.username}</p>
          <h1>{profileName(profile)}</h1>
        </div>
        {profile.biography && (
          <p className="social-biography">{profile.biography}</p>
        )}
        <div className="social-statistics">
          <Link
            to={`${profilePath(profile.username)}?section=followers`}
            state={state}
          >
            {profile.social.followers_count} followers
          </Link>
          <Link
            to={`${profilePath(profile.username)}?section=following`}
            state={state}
          >
            {profile.social.following_count} following
          </Link>
        </div>
        <div className="social-profile-action artist-actions">
          {lead && <PlayTrack track={lead} tone="accent" />}
          {!profile.private && !own && (
            <ReportAction
              kind="account"
              id={profile.id}
              title={`@${profile.username}`}
            />
          )}
          <FollowControl
            profile={profile}
            viewer={viewer}
            own={own}
            fetching={detail.isFetching || account.isPending}
          />
        </div>
      </header>
      <nav className="social-sections" aria-label="Profile sections">
        {sections.map((name) => (
          <Link
            key={name}
            aria-current={section === name ? 'page' : undefined}
            to={`${profilePath(profile.username)}?section=${name}`}
            state={state}
          >
            {name === 'credits'
              ? 'Credits'
              : name[0].toUpperCase() + name.slice(1)}
          </Link>
        ))}
      </nav>
      {section === 'overview' && !profile.private && (
        <ArtistHighlights result={highlights} />
      )}
      {(section !== 'overview' ||
        profile.private ||
        highlights.isError ||
        (highlights.isSuccess && highlights.data.tracks.length === 0)) && (
        <ProfileSection
          key={`${profile.id}:${section}`}
          profile={profile}
          section={section === 'overview' ? 'uploads' : section}
          scope={viewer.scope}
        />
      )}
    </div>
  );
}
export default function Profile() {
  const { username } = useParams();
  const viewer = useViewer();
  return (
    <ProfileContents
      key={`${username}:${viewer.scope}`}
      username={username}
      viewer={viewer}
    />
  );
}
