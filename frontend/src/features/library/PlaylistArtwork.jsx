import { useEffect, useRef } from 'react';
import { useQuery } from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { useViewer } from '../track/data';
import { Cover } from '../../components/Media';
import { imageUrl } from '../discovery/Collection';
import { libraryKey } from './data';
function BlobCover({ blob, title }) {
  const target = useRef(null);
  useEffect(() => {
    const url = URL.createObjectURL(blob);
    target.current.src = url;
    return () => URL.revokeObjectURL(url);
  }, [blob]);
  return (
    <div className="cover">
      <img ref={target} alt={`Artwork for ${title}`} width="400" height="400" />
    </div>
  );
}
export function PlaylistArtwork({ playlist }) {
  const viewer = useViewer();
  const secured =
    playlist.visibility === 'private' &&
    viewer.signedIn &&
    !!playlist.artwork_url;
  const image = useQuery({
    queryKey: [
      ...libraryKey(viewer.scope),
      'artwork',
      playlist.id,
      playlist.updated_at,
    ],
    enabled: secured,
    retry: false,
    queryFn: ({ signal }) =>
      authClient().request('playlists_artwork_retrieve', {
        parameters: { id: playlist.id },
        responseType: 'image',
        signal,
      }),
  });
  if (secured && image.data && !image.isError)
    return <BlobCover blob={image.data} title={playlist.title} />;
  return (
    <Cover
      url={secured ? undefined : imageUrl(playlist.artwork_url)}
      description={`Artwork for ${playlist.title}`}
    />
  );
}
