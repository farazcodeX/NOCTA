import {
  Heart,
  ListMusic,
  Music2,
  Pause,
  Play,
  Repeat2,
  Shuffle,
  SkipBack,
  SkipForward,
  Volume2,
} from 'lucide-react';
import { IconButton } from '../shared/ui/Button';
import { Artwork } from '../shared/ui/Media';

export type DockSample = {
  title: string;
  artist: string;
  artwork: string;
  elapsed: string;
  duration: string;
  progress: string;
};
export function PlayerDock({ sample }: { sample?: DockSample }) {
  return (
    <aside
      className="player-dock glass"
      aria-label={
        sample
          ? 'Player appearance preview — audio unavailable'
          : 'Player — not yet available'
      }
    >
      <div className="player-track">
        <Artwork size="md" src={sample?.artwork} />
        <div>
          <h2>{sample?.title ?? 'Nothing playing'}</h2>
          <p>
            {sample
              ? `${sample.artist} · Design sample`
              : 'Playback coming soon'}
          </p>
        </div>
        <IconButton
          variant="ghost"
          icon={Heart}
          label="Like track — coming soon"
          disabled
        />
      </div>
      <div className="player-center">
        <div className="player-controls">
          <IconButton
            variant="ghost"
            icon={Shuffle}
            label="Shuffle — coming soon"
            disabled
          />
          <IconButton
            variant="ghost"
            icon={SkipBack}
            label="Previous track — coming soon"
            disabled
          />
          <IconButton
            variant="primary"
            icon={sample ? Pause : Play}
            label="Playback — coming soon"
            disabled
          />
          <IconButton
            variant="ghost"
            icon={SkipForward}
            label="Next track — coming soon"
            disabled
          />
          <IconButton
            variant="ghost"
            icon={Repeat2}
            label="Repeat — coming soon"
            disabled
          />
        </div>
        <div className="player-progress" aria-hidden="true">
          <span>{sample?.elapsed ?? '0:00'}</span>
          <span className="progress-line">
            <span style={{ width: sample?.progress ?? '0%' }} />
          </span>
          <span>{sample?.duration ?? '0:00'}</span>
        </div>
      </div>
      <div className="player-options">
        <IconButton
          variant="ghost"
          icon={ListMusic}
          label="Queue — coming soon"
          disabled
        />
        <Volume2 aria-hidden="true" />
        <span className="volume-line" aria-hidden="true" />
      </div>
      <div className="mobile-play">
        <IconButton
          variant="ghost"
          icon={sample ? Pause : Music2}
          label="Player — coming soon"
          disabled
        />
      </div>
    </aside>
  );
}
