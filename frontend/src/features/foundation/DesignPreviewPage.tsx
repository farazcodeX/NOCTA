import { Bell, MoreHorizontal } from 'lucide-react';
import { Link } from 'react-router-dom';
import { IconButton } from '../../shared/ui/Button';
import { Artwork, PlaylistCard, TrackRow } from '../../shared/ui/Media';
import { Section } from '../../shared/ui/SectionHeading';
import { samples } from './fixtures';

export default function DesignPreviewPage() {
  return (
    <>
      <div className="preview-notice">
        Design preview · Approved sample content · No audio{' '}
        <Link to="/design-system">Components</Link>
        <Link to="/">Live shell</Link>
      </div>
      <div className="home-heading">
        <h1>
          <span className="desktop-greeting">Good evening</span>
          <span className="mobile-greeting">Home</span>
        </h1>
        <div className="mobile-header-actions">
          <IconButton
            icon={Bell}
            label="Notifications preview"
            variant="secondary"
            disabled
          />
          <Artwork size="sm" src={samples[3].artwork} round />
        </div>
      </div>
      <div className="quick-mixes">
        {samples.slice(0, 6).map((sample) => (
          <div className="quick-mix" key={sample.title}>
            <Artwork src={sample.artwork} />
            <h3>{sample.title}</h3>
          </div>
        ))}
      </div>
      <div className="mobile-feature">
        <span className="feature-circle feature-circle--one" />
        <span className="feature-circle feature-circle--two" />
        <div>
          <span className="feature-label">Featured</span>
          <h2>Late Night Drive</h2>
          <p>Playlist · Made by NOCTA</p>
        </div>
      </div>
      <Section title="Made for you" className="desktop-recommendations">
        <div className="card-grid">
          {samples.slice(0, 5).map((sample) => (
            <PlaylistCard key={sample.title} {...sample} />
          ))}
        </div>
      </Section>
      <Section title="Recommended for you" className="mobile-recommendations">
        <div className="card-grid">
          {samples.slice(1, 4).map((sample) => (
            <PlaylistCard key={sample.title} {...sample} />
          ))}
        </div>
      </Section>
      <Section title="New releases" className="desktop-recommendations">
        <div className="card-grid">
          {samples.slice(5).map((sample) => (
            <PlaylistCard key={sample.title} {...sample} />
          ))}
        </div>
      </Section>
      <Section title="Trending now" className="mobile-recommendations">
        <div>
          {samples.slice(5, 10).map((sample, index) => (
            <TrackRow
              key={sample.title}
              title={sample.title}
              artist={`Artist ${index + 6}`}
              artwork={sample.artwork}
              trailing={
                <IconButton
                  icon={MoreHorizontal}
                  label={`${sample.title} sample options — unavailable`}
                  variant="ghost"
                  disabled
                />
              }
            />
          ))}
        </div>
      </Section>
    </>
  );
}
