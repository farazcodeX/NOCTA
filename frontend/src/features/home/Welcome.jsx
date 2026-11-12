import { Link } from 'react-router-dom';
import { ContentSection, BlankState } from '../../components/Notice';
import { IconAction } from '../../components/Action';
export default function Welcome() {
  return (
    <>
      <div className="home-top">
        <h1>
          <span className="desktop-only">Good evening</span>
          <span className="phone-only">Home</span>
        </h1>
        <div className="phone-only mobile-top-actions">
          <IconAction
            symbol="bell"
            label="Notifications — coming soon"
            disabled
          />
          <Link className="action" to="/account">
            Account
          </Link>
        </div>
      </div>
      <section className="welcome-feature">
        <small>NOCTA · MUSIC FIRST</small>
        <h2>
          Your sound.
          <br />
          Your space.
        </h2>
        <p>Discovery, search, your library and playback are coming soon.</p>
      </section>
      <ContentSection heading="Made for you">
        <BlankState heading="Make room for new favorites">
          Recommendations will appear here when discovery is connected.
        </BlankState>
      </ContentSection>
      <ContentSection heading="New releases">
        <BlankState heading="More music ahead">
          New releases will appear here when the catalog is connected.
        </BlankState>
      </ContentSection>
    </>
  );
}
