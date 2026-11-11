import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Action, IconAction } from '../../components/Action';
import { CoverCard, TrackLine, ArtistTile } from '../../components/Media';
import {
  ContentSection,
  Status,
  BlankState,
  Placeholder,
  Toast,
} from '../../components/Notice';
import { Field, SearchField } from '../../components/Fields';
import { SegmentedControl } from '../../components/SegmentedControl';
import { ActionMenu } from '../../components/ActionMenu';
import { SurfaceDialog } from '../../components/SurfaceDialog';
import { referenceCards as cards } from './reference-model';
const colors = [
  'canvas',
  'panel',
  'panel-soft',
  'panel-raised',
  'line',
  'ink',
  'ink-secondary',
  'ink-muted',
  'purple',
  'purple-bright',
  'lavender',
  'purple-wash',
];
export default function StyleGuide() {
  const [selection, setSelection] = useState('All');
  const [panel, setPanel] = useState(null);
  const [notice, notify] = useState('');
  const [opaque, setOpaque] = useState(false);
  return (
    <main className="guide">
      <header className="guide-header">
        <Link className="wordmark" to="/">
          NOCTA
        </Link>
        <div className="row">
          <Link to="/design-review">Design review</Link>
          <Link to="/">Live shell</Link>
        </div>
      </header>
      <h1>Foundations</h1>
      <p className="muted">
        Development component reference. Sample artwork and music names are not
        live content.
      </p>
      <ContentSection heading="Palette">
        <div className="swatches">
          {colors.map((color) => (
            <div key={color}>
              <div
                className="swatch-sample"
                style={{ background: `var(--${color})` }}
              />
              <p>{color}</p>
            </div>
          ))}
        </div>
      </ContentSection>
      <ContentSection heading="Typography">
        <div className="column">
          <p className="specimen">Late Night Drive</p>
          <h1>Good evening</h1>
          <h2>Made for you</h2>
          <h3>Neon Streets</h3>
          <p className="muted">Artist One · Metadata and labels</p>
        </div>
      </ContentSection>
      <ContentSection heading="Actions and fields">
        <div className="column">
          <div className="row">
            <Action onClick={() => notify('Primary action preview')}>
              Primary
            </Action>
            <Action
              tone="subtle"
              onClick={() => notify('Secondary action preview')}
            >
              Secondary
            </Action>
            <Action
              tone="outline"
              onClick={() => notify('Outline action preview')}
            >
              Ghost
            </Action>
            <Action disabled>Disabled</Action>
            <IconAction
              symbol="heart"
              label="Like sample"
              onClick={() => notify('Sample action only')}
            />
          </div>
          <Field
            label="Title"
            help="A sample field; nothing is saved."
            placeholder="Name your playlist"
          />
          <Field label="Title validation" invalid help="Enter a title." />
          <SearchField />
          <SegmentedControl
            label="Sample filters"
            choices={['All', 'Music', 'Podcasts']}
            selected={selection}
            onSelect={setSelection}
          >
            <p>
              {selection === 'Podcasts'
                ? 'Visual filter only; no podcast service is implemented.'
                : `${selection} sample styles`}
            </p>
          </SegmentedControl>
          <ActionMenu
            label="Sample actions"
            options={[
              {
                label: 'Show notice',
                run: () => notify('Menu action selected'),
              },
              { label: 'Show dialog', run: () => setPanel('center') },
            ]}
          />
        </div>
      </ContentSection>
      <ContentSection heading="Music components">
        <div className="column">
          <div className="component-gallery">
            {cards.slice(0, 3).map((card) => (
              <CoverCard key={card.title} {...card} />
            ))}
          </div>
          <TrackLine
            title="Neon Streets"
            subtitle="Artist One"
            image={cards[0].image}
            number={1}
            end={<span className="muted">3:42</span>}
          />
          <ArtistTile
            name="Artist One"
            image={cards[2].image}
            action={
              <Action
                tone="outline"
                onClick={() => notify('Artist sample only')}
              >
                Follow
              </Action>
            }
          />
        </div>
      </ContentSection>
      <ContentSection heading="Feedback">
        <div className="column">
          <div className="row">
            {['uploading', 'processing', 'ready', 'failed', 'draft'].map(
              (state) => (
                <Status key={state} state={state} />
              ),
            )}
          </div>
          <Placeholder />
          <BlankState heading="No tracks yet">
            Your tracks will appear here when available.
          </BlankState>
          <BlankState
            error
            heading="Unable to load"
            onRetry={() => notify('Sample retry action')}
          >
            Try again when the connection is available.
          </BlankState>
        </div>
      </ContentSection>
      <ContentSection heading="Floating controls and presentations">
        <div className="column">
          <label className="row">
            <input
              type="checkbox"
              checked={opaque}
              onChange={(event) => {
                setOpaque(event.target.checked);
                document.documentElement.dataset.opaque = String(
                  event.target.checked,
                );
              }}
            />
            Use opaque materials
          </label>
          <div className="material-demo">
            <div className="material">
              Glass belongs to the floating control layer.
            </div>
          </div>
          <div className="row">
            <Action tone="subtle" onClick={() => setPanel('center')}>
              Open modal
            </Action>
            <Action tone="subtle" onClick={() => setPanel('side')}>
              Open drawer
            </Action>
            <Action tone="subtle" onClick={() => setPanel('bottom')}>
              Open sheet
            </Action>
            <Action tone="outline" onClick={() => notify('Toast preview')}>
              Show toast
            </Action>
          </div>
        </div>
      </ContentSection>
      <SurfaceDialog
        visible={panel !== null}
        dismiss={() => setPanel(null)}
        placement={panel ?? 'center'}
        heading={
          panel === 'bottom'
            ? 'Sheet foundation'
            : panel === 'side'
              ? 'Drawer foundation'
              : 'Modal foundation'
        }
      >
        <div className="column">
          <p>
            A focused presentation. Close or Escape returns you to the page.
          </p>
          <Action onClick={() => setPanel(null)}>Done</Action>
        </div>
      </SurfaceDialog>
      {notice && <Toast onClose={() => notify('')}>{notice}</Toast>}
    </main>
  );
}
