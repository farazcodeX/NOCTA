import { Link } from 'react-router-dom';
import { ShellFrame } from '../../layouts/ShellFrame';
import { IconAction } from '../../components/Action';
import { Cover, CoverCard, TrackLine } from '../../components/Media';
import { ContentSection } from '../../components/Notice';
import { referenceCards as cards, referenceShell } from './reference-model';
export default function Review() {
  return (
    <ShellFrame presentation={referenceShell}>
      <div className="review-ribbon" role="note">
        Design samples · No audio<Link to="/style-guide">Guide</Link>
        <Link to="/">Live shell</Link>
      </div>
      <div className="home-top">
        <h1>
          <span className="desktop-only">Good evening</span>
          <span className="phone-only">Home</span>
        </h1>
        <div className="phone-only mobile-top-actions">
          <IconAction
            symbol="bell"
            label="Notification appearance — unavailable"
            disabled
          />
          <Cover url={cards[3].image} round />
        </div>
      </div>
      <div className="quick-access desktop-only">
        {cards.slice(0, 6).map((card) => (
          <article key={card.title}>
            <Cover url={card.image} />
            <h3>{card.title}</h3>
          </article>
        ))}
      </div>
      <div className="mobile-feature phone-only">
        <div>
          <small>Featured</small>
          <h2>Late Night Drive</h2>
          <p>Playlist · Made by NOCTA</p>
        </div>
      </div>
      <ContentSection heading="Made for you" className="desktop-only">
        <div className="shelf">
          {cards.slice(0, 5).map((card) => (
            <CoverCard key={card.title} {...card} />
          ))}
        </div>
      </ContentSection>
      <ContentSection heading="Recommended for you" className="phone-only">
        <div className="shelf">
          {cards.slice(1, 4).map((card) => (
            <CoverCard key={card.title} {...card} />
          ))}
        </div>
      </ContentSection>
      <ContentSection heading="New releases" className="desktop-only">
        <div className="shelf">
          {cards.slice(5).map((card) => (
            <CoverCard key={card.title} {...card} />
          ))}
        </div>
      </ContentSection>
      <ContentSection heading="Trending now" className="phone-only">
        {cards.slice(5).map((card, index) => (
          <TrackLine
            key={card.title}
            title={card.title}
            subtitle={`Artist ${index + 6}`}
            image={card.image}
            end={
              <IconAction
                symbol="more"
                label="Sample options — unavailable"
                disabled
              />
            }
          />
        ))}
      </ContentSection>
    </ShellFrame>
  );
}
