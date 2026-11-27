import { ReportAction } from '../safety/ReportAction';
import { TrackCard } from '../discovery/Collection';
import { QueueTrack } from '../playback/Controls';
import { LikeTrack, AddToPlaylist } from './TrackActions';
import '../../styles/library.css';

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
