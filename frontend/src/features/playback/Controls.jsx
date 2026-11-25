import { useState } from 'react';
import { usePlayer } from './Player';
import { Action, IconAction } from '../../components/Action';
import { SurfaceDialog } from '../../components/SurfaceDialog';
export function PlayTrack({ track, tone }) {
  const player = usePlayer();
  const active = !!player?.track && player.track.id === track.id;
  return (
    <IconAction
      tone={tone}
      symbol={active && player.playing ? 'pause' : 'play'}
      label={`${active && player.playing ? 'Pause' : 'Play'} ${track.title}`}
      aria-pressed={active && player.playing}
      disabled={!player || (active && player.busy)}
      onClick={() => (active ? player.toggle() : player.play(track))}
    />
  );
}
export function QueueTrack({ track }) {
  const player = usePlayer();
  return (
    <IconAction
      symbol="queue"
      label={`Add ${track.title} to queue`}
      disabled={!player}
      onClick={() => player.enqueue(track)}
    />
  );
}
export function QueueControls() {
  const player = usePlayer();
  const [open, setOpen] = useState(false);
  if (!player) return null;
  return (
    <>
      <IconAction
        symbol="queue"
        label="Open queue"
        onClick={() => setOpen(true)}
      />
      <SurfaceDialog
        heading="Queue"
        placement="bottom"
        visible={open}
        dismiss={() => setOpen(false)}
      >
        {!player.queue.length ? (
          <p>Your queue is empty.</p>
        ) : (
          <>
            <Action tone="outline" onClick={player.clear}>
              Clear queue
            </Action>
            <ol className="playback-queue">
              {player.queue.map((track, index) => (
                <li key={track.id}>
                  <span>{track.title}</span>
                  <div className="row">
                    <PlayTrack track={track} />
                    <Action
                      tone="subtle"
                      onClick={() => player.enqueue(track, true)}
                    >
                      Play next
                    </Action>
                    <Action
                      tone="subtle"
                      aria-label={`Move ${track.title} up`}
                      disabled={!index}
                      onClick={() => player.move(track.id, -1)}
                    >
                      ↑
                    </Action>
                    <Action
                      tone="subtle"
                      aria-label={`Move ${track.title} down`}
                      disabled={index === player.queue.length - 1}
                      onClick={() => player.move(track.id, 1)}
                    >
                      ↓
                    </Action>
                    <IconAction
                      symbol="close"
                      label={`Remove ${track.title}`}
                      onClick={() => player.remove(track.id)}
                    />
                  </div>
                </li>
              ))}
            </ol>
          </>
        )}
        <label className="queue-range">
          Volume
          <input
            className="playback-range"
            type="range"
            min="0"
            max="1"
            step="0.01"
            value={player.volume}
            onChange={(event) => player.setVolume(Number(event.target.value))}
          />
        </label>
        <div className="row queue-options">
          <Action
            tone="outline"
            aria-pressed={player.muted}
            onClick={() => player.setMuted(!player.muted)}
          >
            Mute
          </Action>
          <Action
            tone="outline"
            aria-pressed={player.shuffle}
            onClick={() => player.setShuffle(!player.shuffle)}
          >
            Shuffle
          </Action>
          <Action
            tone="outline"
            onClick={() =>
              player.setRepeat(
                player.repeat === 'off'
                  ? 'all'
                  : player.repeat === 'all'
                    ? 'one'
                    : 'off',
              )
            }
          >
            Repeat: {player.repeat}
          </Action>
        </div>
        {player.track && (
          <>
            <label className="queue-range">
              Seek
              <input
                className="playback-range"
                type="range"
                min="0"
                max={player.duration || 1}
                step="0.1"
                value={Math.min(player.time, player.duration || 1)}
                onChange={(event) => player.seek(Number(event.target.value))}
              />
            </label>
            <div className="row">
              <IconAction
                symbol="previous"
                label="Previous track"
                onClick={() => player.step(-1)}
              />
              <IconAction
                symbol="next"
                label="Next track"
                onClick={() => player.step(1)}
              />
            </div>
          </>
        )}
        {player.error && (
          <p role="alert">
            {player.error}
            <Action
              tone="outline"
              onClick={() => player.play(player.track, player.time)}
            >
              Retry playback
            </Action>
          </p>
        )}
      </SurfaceDialog>
    </>
  );
}
export function Waveform({ track }) {
  const player = usePlayer();
  if (!player || player.track?.id !== track.id || !player.peaks.length)
    return null;
  return (
    <div className="playback-waveform">
      <div aria-hidden="true">
        {player.peaks.map((height, index) => (
          <span
            key={index}
            data-played={
              index / player.peaks.length <=
              player.time / (player.duration || 1)
            }
            style={{ height: `${Math.max(3, height * 100)}%` }}
          />
        ))}
      </div>
      <input
        aria-label="Seek waveform"
        className="playback-range"
        type="range"
        min="0"
        max={player.duration || 1}
        step="0.1"
        value={Math.min(player.time, player.duration || 1)}
        onChange={(event) => player.seek(Number(event.target.value))}
      />
    </div>
  );
}
