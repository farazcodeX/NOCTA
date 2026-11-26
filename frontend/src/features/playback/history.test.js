import { expect, it } from 'vitest';
import { createListeningAttempt, observeListening } from './history';

it('ignores loading, seeks, duplicate callbacks and muted playback, then submits once', () => {
  const attempt = createListeningAttempt({
    historyId: 'id',
    historyThreshold: 2,
  });
  const audio = {
    currentTime: 0,
    paused: true,
    seeking: false,
    muted: false,
    volume: 1,
    playbackRate: 1,
  };
  const sample = (position, now) => {
    audio.currentTime = position;
    return observeListening(attempt, audio, now);
  };
  expect(sample(0, 0)).toBe(false);
  expect(sample(0, 2000)).toBe(false);
  audio.paused = false;
  expect(sample(0, 2200)).toBe(false);
  expect(sample(20, 2300)).toBe(false);
  expect(sample(20, 2700)).toBe(false);
  audio.muted = true;
  expect(sample(21, 3700)).toBe(false);
  audio.muted = false;
  expect(sample(21, 3800)).toBe(false);
  expect(sample(22, 4800)).toBe(false);
  // Source reload or renewal discards only the sample, keeping the same attempt.
  attempt.sample = null;
  expect(sample(22, 5000)).toBe(false);
  expect(sample(23, 6000)).toBe(true);
  expect(sample(24, 7000)).toBe(false);
  expect(createListeningAttempt(null)).toBeNull();
});
