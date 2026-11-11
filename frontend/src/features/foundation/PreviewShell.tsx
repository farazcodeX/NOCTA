import { AppShell } from '../../layouts/AppShell';
import { samples } from './fixtures';
export default function PreviewShell() {
  return (
    <AppShell
      preview
      playlists={[1, 2, 3, 4, 7].map((index) => samples[index].title)}
      sample={{
        title: 'Neon Streets',
        artist: 'Artist One',
        artwork: samples[0].artwork,
        elapsed: '1:24',
        duration: '3:42',
        progress: '38%',
      }}
    />
  );
}
