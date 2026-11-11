import { Cover } from '../components/Media';
import { IconAction } from '../components/Action';
import { Symbol } from '../components/Symbol';
export function TransportBar({ sample }) {
  return (
    <aside
      className="transport-bar material"
      aria-label="Music player foundation — playback coming soon"
    >
      <div className="transport-identity">
        <Cover url={sample?.cover} />
        <div>
          <h2>{sample?.title ?? 'Nothing playing'}</h2>
          <p>{sample?.artist ?? 'Playback coming soon'}</p>
        </div>
        <IconAction symbol="heart" label="Like — coming soon" disabled />
      </div>
      <div className="transport-main">
        <div className="transport-actions">
          {[
            'shuffle',
            'previous',
            sample ? 'pause' : 'play',
            'next',
            'repeat',
          ].map((symbol, index) => (
            <IconAction
              key={symbol}
              symbol={symbol}
              tone={index === 2 ? 'accent' : 'subtle'}
              label={`${symbol} — coming soon`}
              disabled
            />
          ))}
        </div>
        <div className="transport-position" aria-hidden="true">
          <span>{sample?.elapsed ?? '0:00'}</span>
          <div className="position-track">
            <span style={{ inlineSize: sample?.progress ?? '0%' }} />
          </div>
          <span>{sample?.length ?? '0:00'}</span>
        </div>
      </div>
      <div className="transport-volume">
        <IconAction symbol="queue" label="Queue — coming soon" disabled />
        <Symbol name="volume" />
        <span />
      </div>
      <div className="transport-mobile">
        <IconAction
          symbol={sample ? 'pause' : 'play'}
          label="Play — coming soon"
          disabled
        />
      </div>
    </aside>
  );
}
