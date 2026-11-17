import { Link } from 'react-router-dom';
import { useViewer } from '../track/data';
import { ActivityList } from './ActivityList';
import { useSocialCollection } from './data';
import '../../styles/social.css';
function FeedContents({ scope }) {
  const result = useSocialCollection('feed_list', scope);
  return (
    <div className="social-page">
      <header className="social-feed-heading">
        <p className="social-caption">From your circle</p>
        <h1>Following</h1>
        <p>
          Public releases and music activity from people you follow, alongside
          your own.
        </p>
        <Link className="discovery-link" to="/discover">
          Find people through music
        </Link>
      </header>
      <ActivityList result={result} label="Following activity" />
    </div>
  );
}
export default function Feed() {
  const viewer = useViewer();
  return <FeedContents key={viewer.scope} scope={viewer.scope} />;
}
