import { SegmentedControl } from '../../components/SegmentedControl';
import { ReportAction } from '../safety/ReportAction';
import { PlaylistArtwork } from './PlaylistArtwork';
import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useViewer } from '../track/data';
import { TrackCard, CollectionState } from '../discovery/Collection';
import { Action } from '../../components/Action';
import { QueueTrack } from '../playback/Controls';
import { useLibraryCollection } from './data';
import { PlaylistForm } from './PlaylistForm';
import { LikeTrack, AddToPlaylist } from './TrackActions';
import '../../styles/library.css';
export function PlaylistCard({ playlist, shared = false }) {
  return (
    <Link
      className="library-playlist"
      to={`/playlists/${playlist.id}`}
      state={shared ? { sharedLibrary: true } : undefined}
    >
      {shared ? (
        <div className="shelf-sleeve">
          <PlaylistArtwork playlist={playlist} />
        </div>
      ) : (
        <PlaylistArtwork playlist={playlist} />
      )}
      <h3>{playlist.title}</h3>
      <p>{playlist.description || `${playlist.visibility} playlist`}</p>
    </Link>
  );
}
export function LibraryTrack({ track, index, children }) {
  return (
    <li className="library-track">
      <TrackCard track={track} row index={index} />
      <div className="library-track-actions">
        <QueueTrack track={track} />
        <LikeTrack track={track} />
        <AddToPlaylist track={track} />
        {track.visibility === 'public' && track.status === 'published' && (
          <ReportAction kind="track" id={track.id} title={track.title} />
        )}
        {children}
      </div>
    </li>
  );
}
function LibraryContents({ viewer }) {
  const [create, setCreate] = useState(false);
  const likes = useLibraryCollection('me_likes_list', viewer.scope);
  const [params, setParams] = useSearchParams();
  const shared = params.get('view') === 'shared';
  const playlists = useLibraryCollection(
    shared ? 'me_playlists_shared_list' : 'me_playlists_list',
    viewer.scope,
  );
  return (
    <div className="library-page">
      <header className="library-heading">
        <div>
          <p className="library-caption">Your collection</p>
          <h1>Library</h1>
          <p>The music you keep coming back to.</p>
        </div>
        <Action onClick={() => setCreate(true)}>Create playlist</Action>
      </header>
      <section className="content-section" aria-labelledby="library-playlists">
        <div className="section-heading">
          <h2 id="library-playlists">My playlists</h2>
          <a href="#liked-tracks">Go to liked tracks</a>
        </div>
        <SegmentedControl
          label="Playlist collection"
          choices={['Owned', 'Shared']}
          selected={shared ? 'Shared' : 'Owned'}
          onSelect={(view) =>
            setParams(view === 'Shared' ? { view: 'shared' } : {})
          }
        >
          <CollectionState
            result={playlists.isError ? { ...playlists, items: [] } : playlists}
            label={shared ? 'Shared playlists' : 'Playlists'}
            emptyMessage={
              shared
                ? 'Playlists other people share with you appear here.'
                : 'Create a playlist to bring your favorite tracks together.'
            }
          >
            <div className={shared ? 'shared-shelf' : 'library-grid'}>
              {playlists.items.map((playlist) => (
                <PlaylistCard
                  key={playlist.id}
                  playlist={playlist}
                  shared={shared}
                />
              ))}
            </div>
          </CollectionState>
        </SegmentedControl>
      </section>
      <section
        className="content-section"
        id="liked-tracks"
        aria-labelledby="library-likes"
      >
        <h2 id="library-likes">Liked tracks</h2>
        <p className="library-caption">
          Save a track with Like to find it here.
        </p>
        <CollectionState
          result={likes}
          label="Liked tracks"
          emptyMessage="Like a track while browsing to save it in your library."
        >
          <ol className="library-tracks">
            {likes.items.map((track, index) => (
              <LibraryTrack key={track.id} track={track} index={index} />
            ))}
          </ol>
        </CollectionState>
      </section>
      {create && (
        <PlaylistForm scope={viewer.scope} dismiss={() => setCreate(false)} />
      )}
    </div>
  );
}
export default function Library() {
  const viewer = useViewer();
  return <LibraryContents key={viewer.scope} viewer={viewer} />;
}
