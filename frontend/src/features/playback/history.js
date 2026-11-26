import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';

export const historyOperation = 'me_recently_played_list';

export function createListeningAttempt(ticket) {
  if (
    !ticket?.historyId ||
    !Number.isFinite(ticket.historyThreshold) ||
    ticket.historyThreshold <= 0
  )
    return null;
  return {
    id: ticket.historyId,
    threshold: ticket.historyThreshold,
    scope: session.scope(),
    seconds: 0,
    sample: null,
    submitted: false,
  };
}

export function observeListening(attempt, audio, now) {
  if (!attempt || attempt.submitted) return false;
  if (audio.paused || audio.seeking || audio.muted || audio.volume === 0) {
    attempt.sample = null;
    return false;
  }
  const previous = attempt.sample;
  attempt.sample = { position: audio.currentTime, now };
  if (!previous) return false;
  const delta = audio.currentTime - previous.position;
  const elapsed = (now - previous.now) / 1000;
  if (elapsed <= 0 || delta <= 0 || delta > elapsed * audio.playbackRate + 0.25)
    return false;
  attempt.seconds += Math.min(delta, elapsed);
  if (attempt.seconds < attempt.threshold) return false;
  attempt.submitted = true;
  return true;
}

export async function recordListening(attempt, cache, signal) {
  if (!session.read() || session.scope() !== attempt.scope) return;
  try {
    await authClient().request('playback_sessions_recently_played_create', {
      parameters: { id: attempt.id },
      payload: { seconds: attempt.threshold },
      signal,
    });
    if (session.scope() === attempt.scope)
      await cache?.invalidateQueries({
        queryKey: ['library', attempt.scope, historyOperation],
      });
  } catch {
    // History is optional. Playback and ticket recovery continue independently.
  }
}
