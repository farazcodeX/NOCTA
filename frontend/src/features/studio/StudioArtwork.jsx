import { useEffect, useRef } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Cover } from '../../components/Media';
import { authClient } from '../../authentication/client';
import { useViewer } from '../track/data';
import { studioKey } from './data';
function BlobArtwork({ blob, title, className }) {
  const image = useRef(null);
  useEffect(() => {
    const url = URL.createObjectURL(blob);
    image.current.src = url;
    return () => URL.revokeObjectURL(url);
  }, [blob]);
  return (
    <div className={`cover ${className}`}>
      <img ref={image} alt={`Artwork for ${title}`} width="400" height="400" />
    </div>
  );
}
export function StudioArtwork({ track, className = '' }) {
  const { scope } = useViewer();
  const image = useQuery({
    queryKey: [...studioKey(scope), 'artwork', track.id],
    enabled: !!track.artwork_url,
    staleTime: Infinity,
    retry: false,
    queryFn: ({ signal }) =>
      authClient().request('tracks_artwork_retrieve', {
        parameters: { id: track.id },
        responseType: 'image',
        signal,
      }),
  });
  if (image.data && !image.isError)
    return (
      <BlobArtwork
        blob={image.data}
        title={track.title}
        className={className}
      />
    );
  return <Cover className={className} />;
}
