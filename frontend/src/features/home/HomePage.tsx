import { Bell, UserRound } from 'lucide-react';
import { IconButton } from '../../shared/ui/Button';
import { EmptyState } from '../../shared/ui/Feedback';
import { Section } from '../../shared/ui/SectionHeading';
export default function HomePage() {
  return (
    <>
      <div className="home-heading">
        <h1>
          <span className="desktop-greeting">Good evening</span>
          <span className="mobile-greeting">Home</span>
        </h1>
        <div className="mobile-header-actions">
          <IconButton
            icon={Bell}
            label="Notifications — coming soon"
            disabled
            variant="secondary"
          />
          <IconButton
            icon={UserRound}
            label="Profile — coming soon"
            disabled
            variant="secondary"
          />
        </div>
      </div>
      <div className="home-intro">
        <span className="eyebrow">MUSIC FIRST</span>
        <h2>A home for your sound.</h2>
        <p>Discover, collect and share the music you love.</p>
        <p className="availability-note">
          Discovery, search, your library and playback are coming soon.
        </p>
      </div>
      <Section title="Made for you">
        <EmptyState
          title="Your music, in one place"
          description="Your recommendations will appear here when discovery is available."
        />
      </Section>
      <Section title="New releases">
        <EmptyState
          title="More music ahead"
          description="New releases will appear here when the catalog is connected."
        />
      </Section>
    </>
  );
}
