import { ReportAction } from '../safety/ReportAction';
import { PlaylistArtwork } from './PlaylistArtwork';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useViewer } from '../track/data';
import { TrackCard, CollectionState } from '../discovery/Collection';
import { Action } from '../../components/Action';
import { QueueTrack } from '../playback/Controls';
import { useLibraryCollection } from './data';
import { PlaylistForm } from './PlaylistForm';
import { LikeTrack, AddToPlaylist } from './TrackActions';
import '../../styles/library.css';
export function PlaylistCard({ playlist }) {
  return (
    <Link className="library-playlist" to={`/playlists/${playlist.id}`}>
      <PlaylistArtwork playlist={playlist} />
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
  const playlists = useLibraryCollection('me_playlists_list', viewer.scope);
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
        <CollectionState
          result={playlists}
          label="Playlists"
          emptyMessage="Create a playlist to bring your favorite tracks together."
        >
          <div className="library-grid">
            {playlists.items.map((playlist) => (
              <PlaylistCard key={playlist.id} playlist={playlist} />
            ))}
          </div>
        </CollectionState>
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
