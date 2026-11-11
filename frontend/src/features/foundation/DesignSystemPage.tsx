import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Heart, Play } from 'lucide-react';
import { Button, IconButton } from '../../shared/ui/Button';
import { Input, SearchInput } from '../../shared/ui/Input';
import { Tabs } from '../../shared/ui/Tabs';
import {
  Artwork,
  ArtistCard,
  PlaylistCard,
  TrackRow,
} from '../../shared/ui/Media';
import { Section } from '../../shared/ui/SectionHeading';
import {
  EmptyState,
  ErrorState,
  Skeleton,
  StatusIndicator,
} from '../../shared/ui/Feedback';
import { Modal, BottomSheet, Drawer } from '../../shared/ui/Overlay';
import { Dropdown } from '../../shared/ui/Dropdown';
import { Tooltip } from '../../shared/ui/Tooltip';
import { Toast } from '../../shared/ui/Toast';
import { samples } from './fixtures';
const colorTokens = [
  'background',
  'surface',
  'surface-2',
  'elevated',
  'border',
  'text',
  'text-2',
  'muted',
  'primary',
  'bright',
  'lavender',
  'tint',
];
export default function DesignSystemPage() {
  const [tab, setTab] = useState('all');
  const [overlay, setOverlay] = useState<'modal' | 'drawer' | 'sheet' | null>(
    null,
  );
  const [toast, setToast] = useState<string | null>(null);
  const [solid, setSolid] = useState(false);
  return (
    <main className="design-system">
      <header className="stack">
        <Link to="/" className="brand">
          NOCTA
        </Link>
        <h1>Design foundations</h1>
        <p className="text-secondary">
          Development only. Approved sample content; no production catalog or
          audio.
        </p>
        <div className="cluster">
          <Link to="/design-preview">Preview application shell</Link>
          <Link to="/">Live shell</Link>
        </div>
      </header>
      <Section title="Color">
        <div className="swatch-grid">
          {colorTokens.map((token) => (
            <div key={token}>
              <div
                className="swatch"
                style={{ background: `var(--color-${token})` }}
              />
              <span>{token}</span>
            </div>
          ))}
        </div>
      </Section>
      <Section title="Typography">
        <div className="type-specimen stack">
          <p className="type-display">Late Night Drive</p>
          <h1>Good evening</h1>
          <h2>Made for you</h2>
          <h3>Neon Streets</h3>
          <p className="text-secondary">
            Artist One · Metadata 13px / Artist 14px / Title 16px
          </p>
        </div>
      </Section>
      <Section title="Buttons & inputs">
        <div className="stack">
          <div className="cluster">
            <Button onClick={() => setToast('Primary button activated')}>
              Primary
            </Button>
            <Button
              variant="secondary"
              onClick={() => setToast('Secondary button activated')}
            >
              Secondary
            </Button>
            <Button
              variant="ghost"
              onClick={() => setToast('Ghost button activated')}
            >
              Ghost
            </Button>
            <Button disabled>Disabled</Button>
            <Tooltip text="Like button appearance">
              <IconButton
                icon={Heart}
                label="Like sample"
                variant="ghost"
                onClick={() => setToast('Sample action only')}
              />
            </Tooltip>
          </div>
          <Input
            label="Playlist title"
            placeholder="A name for your playlist"
            hint="Sample input only; changes are not saved."
          />
          <Input
            label="Title with error"
            defaultValue=""
            error="Enter a title."
          />
          <SearchInput />
          <Tabs
            label="Sample content filters"
            items={[
              { id: 'all', label: 'All' },
              { id: 'music', label: 'Music' },
              { id: 'podcasts', label: 'Podcasts' },
            ]}
            value={tab}
            onChange={setTab}
          >
            <p>
              {tab === 'all'
                ? 'All content styles'
                : tab === 'music'
                  ? 'Music styles selected'
                  : 'Podcast style preview only; no podcast service is implemented.'}
            </p>
          </Tabs>
          <Dropdown
            label="Sample menu"
            items={[
              {
                label: 'Show notification',
                onSelect: () => setToast('Menu selection confirmed'),
              },
              { label: 'Open modal', onSelect: () => setOverlay('modal') },
            ]}
          />
        </div>
      </Section>
      <Section title="Media components">
        <p className="text-secondary">
          Artwork below is reconstructed from the approved geometric samples for
          this preview only.
        </p>
        <div className="component-cards">
          {samples.slice(0, 3).map((sample) => (
            <PlaylistCard key={sample.title} {...sample} />
          ))}
        </div>
        <TrackRow
          title="Neon Streets"
          artist="Artist One"
          artwork={samples[0].artwork}
          duration="3:42"
          index={1}
          trailing={
            <IconButton
              icon={Play}
              label="Sample track appearance — no audio"
              variant="ghost"
              disabled
            />
          }
        />
        <ArtistCard
          name="Artist One"
          artwork={samples[2].artwork}
          action={
            <Button
              variant="ghost"
              onClick={() => setToast('Artist sample action')}
            >
              Follow
            </Button>
          }
        />
        <div className="cluster">
          <Artwork size="sm" />
          <Artwork size="md" />
          <Artwork size="lg" round />
        </div>
      </Section>
      <Section title="Feedback & states">
        <div className="stack">
          <div className="cluster">
            {(
              [
                'uploading',
                'processing',
                'ready',
                'failed',
                'draft',
                'warning',
              ] as const
            ).map((status) => (
              <StatusIndicator key={status} status={status} />
            ))}
          </div>
          <Skeleton label="Sample loading state" variant="row" />
          <EmptyState
            title="No tracks yet"
            description="Tracks will appear here when available."
          />
          <ErrorState onRetry={() => setToast('Sample retry requested')} />
        </div>
      </Section>
      <Section title="Floating materials & overlays">
        <div className="stack">
          <label className="cluster">
            <input
              type="checkbox"
              checked={solid}
              onChange={(event) => {
                setSolid(event.target.checked);
                document.documentElement.dataset.transparency = event.target
                  .checked
                  ? 'reduced'
                  : 'default';
              }}
            />
            Use opaque surfaces (browser accessibility fallback)
          </label>
          <div className="material-sample">
            <div className="glass material-control">
              Glass is reserved for floating controls.
            </div>
          </div>
          <div className="cluster">
            <Button variant="secondary" onClick={() => setOverlay('modal')}>
              Open modal
            </Button>
            <Button variant="secondary" onClick={() => setOverlay('drawer')}>
              Open drawer
            </Button>
            <Button variant="secondary" onClick={() => setOverlay('sheet')}>
              Open bottom sheet
            </Button>
            <Button
              variant="ghost"
              onClick={() => setToast('Notification preview')}
            >
              Show toast
            </Button>
          </div>
        </div>
      </Section>
      <Modal
        open={overlay === 'modal'}
        onClose={() => setOverlay(null)}
        title="Modal foundation"
      >
        <p>One focused task, with keyboard focus contained in the dialog.</p>
        <Button onClick={() => setOverlay(null)}>Done</Button>
      </Modal>
      <Drawer
        open={overlay === 'drawer'}
        onClose={() => setOverlay(null)}
        title="Drawer foundation"
      >
        <p>A supporting panel. Escape or Close returns to the page.</p>
      </Drawer>
      <BottomSheet
        open={overlay === 'sheet'}
        onClose={() => setOverlay(null)}
        title="Sheet foundation"
      >
        <div className="stack">
          <p>
            A mobile presentation foundation. Swipe down on the handle, press
            Escape, or close.
          </p>
          <Button onClick={() => setOverlay(null)}>Done</Button>
        </div>
      </BottomSheet>
      {toast && <Toast message={toast} onDismiss={() => setToast(null)} />}
    </main>
  );
}
