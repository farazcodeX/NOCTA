// Presentation data transcribed from source PNGs, never an API response or live catalog.
import violet from '../../assets/violet-disc.svg';
import blue from '../../assets/blue-blocks.svg';
import mint from '../../assets/mint-orbit.svg';
import pink from '../../assets/pink-disc.svg';
import plum from '../../assets/plum-blocks.svg';
import rose from '../../assets/rose-orbit.svg';
export const referenceCards = [
  { title: 'Daily Mix 1', subtitle: 'Artists you play most', image: violet },
  {
    title: 'Late Night Drive',
    subtitle: 'Synthwave and slow beats',
    image: blue,
  },
  { title: 'Focus Flow', subtitle: 'Instrumentals for deep work', image: mint },
  { title: 'Morning Run', subtitle: 'Upbeat tracks to start', image: pink },
  { title: 'Chill Acoustic', subtitle: 'Soft guitars and vocals', image: plum },
  { title: 'Release Radar', subtitle: 'New music you follow', image: rose },
  {
    title: 'Throwback Hits',
    subtitle: 'Songs you grew up with',
    image: violet,
  },
  { title: 'Jazz Corner', subtitle: 'Quiet evenings', image: blue },
  { title: 'Road Trip', subtitle: 'Windows down', image: mint },
  { title: 'Deep House', subtitle: 'Late and low', image: pink },
];
export const referenceShell = {
  railTitles: [1, 2, 3, 4, 7].map((index) => referenceCards[index].title),
  player: {
    title: 'Neon Streets',
    artist: 'Artist One',
    cover: violet,
    elapsed: '1:24',
    length: '3:42',
    progress: '38%',
  },
};
