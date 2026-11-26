import { useState } from 'react';
import { SurfaceDialog } from '../components/SurfaceDialog';
import { artworkStyle, imageUrl } from '../features/discovery/Collection';
import { usePlayer } from '../features/playback/Player';
import { QueueControls } from '../features/playback/Controls';
import { Cover } from '../components/Media';
import { IconAction } from '../components/Action';
import { Symbol } from '../components/Symbol';
export function TransportBar({ sample }) {
  const player = usePlayer();
  const live = !sample && player;
  const format = (value) =>
    `${Math.floor(value / 60)}:${String(Math.floor(value % 60)).padStart(2, '0')}`;
  const current = live?.track;
  const [expanded, setExpanded] = useState(false);
  const cover =
    current?.visibility === 'public'
      ? imageUrl(current.artwork_url)
      : sample?.cover;
  const artist =
    current?.artist_details?.map((person) => person.name).join(', ') ||
    sample?.artist;
  const transport = (
    <div className="transport-main">
      <div className="transport-actions">
        {[
          'shuffle',
          'previous',
          live?.playing || sample ? 'pause' : 'play',
          'next',
          'repeat',
        ].map((symbol, index) => (
          <IconAction
            key={index}
            symbol={symbol}
            tone={index === 2 ? 'accent' : 'subtle'}
            label={
              symbol === 'repeat'
                ? `Repeat: ${live?.repeat || 'off'}`
                : symbol === 'play' || symbol === 'pause'
                  ? `${symbol} playback`
                  : symbol
            }
            aria-pressed={
              symbol === 'shuffle'
                ? !!live?.shuffle
                : symbol === 'repeat'
                  ? live?.repeat !== 'off'
                  : undefined
            }
            disabled={
              !live || (!current && !['shuffle', 'repeat'].includes(symbol))
            }
            onClick={() => {
              if (symbol === 'shuffle') live.setShuffle(!live.shuffle);
              else if (symbol === 'repeat')
                live.setRepeat(
                  live.repeat === 'off'
                    ? 'all'
                    : live.repeat === 'all'
                      ? 'one'
                      : 'off',
                );
              else if (symbol === 'previous' || symbol === 'next')
                live.step(symbol === 'next' ? 1 : -1);
              else void live.toggle();
            }}
          />
        ))}
      </div>
      <div className="transport-position">
        <span>{live ? format(live.time) : (sample?.elapsed ?? '0:00')}</span>
        <div className="position-track">
          {live && current && (
            <input
              className="playback-seek"
              aria-label="Seek playback"
              type="range"
              min="0"
              max={live.duration || 1}
              step="0.1"
              value={Math.min(live.time, live.duration || 1)}
              onChange={(event) => live.seek(Number(event.target.value))}
            />
          )}
          <span
            style={{
              inlineSize: live
                ? `${(live.time / (live.duration || 1)) * 100}%`
                : (sample?.progress ?? '0%'),
            }}
          />
        </div>
        <span>{live ? format(live.duration) : (sample?.length ?? '0:00')}</span>
      </div>
    </div>
  );
  return (
    <aside className="transport-bar material" aria-label="Music player">
      <div className="transport-identity">
        {current ? (
          <button
            type="button"
            className="player-art-trigger"
            aria-label="Open now playing"
            aria-haspopup="dialog"
            onClick={() => setExpanded(true)}
          >
            <Cover url={cover} />
          </button>
        ) : (
          <Cover url={cover} />
        )}
        <div>
          <h2>{current?.title ?? sample?.title ?? 'Nothing playing'}</h2>
          <p>{artist || (current ? '' : 'Choose a track')}</p>
        </div>
      </div>
      {transport}
      <div className="transport-volume">
        {live ? (
          <QueueControls />
        ) : (
          <IconAction symbol="queue" label="Queue — coming soon" disabled />
        )}
        {live ? (
          <>
            <IconAction
              symbol="volume"
              label="Mute playback"
              aria-pressed={live.muted}
              onClick={() => live.setMuted(!live.muted)}
            />
            <input
              aria-label="Playback volume"
              type="range"
              min="0"
              max="1"
              step="0.01"
              value={live.volume}
              onChange={(event) => live.setVolume(Number(event.target.value))}
            />
          </>
        ) : (
          <>
            <Symbol name="volume" />
            <span />
          </>
        )}
      </div>
      <div className="transport-mobile">
        {live && <QueueControls />}
        <IconAction
          symbol={live?.playing || sample ? 'pause' : 'play'}
          label={live?.playing ? 'Pause playback' : 'Play playback'}
          disabled={!current}
          onClick={() => live.toggle()}
        />
      </div>
      {live?.busy && (
        <span className="player-buffering" role="status">
          Buffering audio
        </span>
      )}
      {live?.error && (
        <div className="playback-problem" role="alert">
          {live.error}
          <button
            className="action action-subtle"
            onClick={() => live.play(current, live.time)}
          >
            Retry playback
          </button>
        </div>
      )}
      {current && expanded && (
        <SurfaceDialog
          heading="Now playing"
          visible
          dismiss={() => setExpanded(false)}
        >
          <div
            className="player-expanded catalog-atmosphere"
            style={artworkStyle(cover)}
          >
            <Cover url={cover} />
            <div className="player-expanded-info">
              <h3>{current.title}</h3>
              {artist && <p>{artist}</p>}
              {transport}
              <label className="queue-range">
                Volume
                <input
                  className="playback-range"
                  type="range"
                  min="0"
                  max="1"
                  step="0.01"
                  value={live.volume}
                  onChange={(event) =>
                    live.setVolume(Number(event.target.value))
                  }
                />
              </label>
              {live.busy && <p role="status">Buffering audio</p>}
            </div>
          </div>
        </SurfaceDialog>
      )}
    </aside>
  );
}
