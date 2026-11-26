import {
  createContext,
  useContext,
  useEffect,
  useEffectEvent,
  useRef,
  useState,
} from 'react';
import {
  createListeningAttempt,
  observeListening,
  recordListening,
} from './history';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { adjacent, readPreferences, streamUrl } from './media';
const Context = createContext(null);
export const usePlayer = () => useContext(Context);
export function PlayerProvider({ children, cache }) {
  const listening = useRef(null);
  const historyRequests = useRef(new Set());
  const audio = useRef(null),
    request = useRef(null),
    renewal = useRef(null),
    warmup = useRef(null),
    renewalRequest = useRef(null),
    ticket = useRef(null),
    generation = useRef(0),
    pendingSeek = useRef(0),
    resume = useRef(false),
    intent = useRef(false);
  const [preferences] = useState(readPreferences);
  const [queue, setQueue] = useState(() =>
    preferences.ids.map((id) => ({ id, title: 'Queued track' })),
  );
  const [track, setTrack] = useState(null),
    [playing, setPlaying] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    [time, setTime] = useState(0),
    [duration, setDuration] = useState(0),
    [volume, setVolume] = useState(preferences.volume),
    [muted, setMuted] = useState(false),
    [repeat, setRepeat] = useState('off'),
    [shuffle, setShuffle] = useState(false),
    [peaks, setPeaks] = useState([]),
    [retryAt, setRetryAt] = useState(0);
  const state = useRef(null);
  const expiresAt = useRef(0);
  function cancelRenewal() {
    clearTimeout(renewal.current);
    warmup.current = null;
    renewalRequest.current?.controller.abort();
    renewalRequest.current = null;
    ticket.current = null;
    expiresAt.current = 0;
  }
  function resetListeningSample() {
    if (listening.current) listening.current.sample = null;
  }
  function cancelHistory() {
    listening.current = null;
    for (const controller of historyRequests.current) controller.abort();
    historyRequests.current.clear();
  }
  function stop() {
    cancelHistory();
    generation.current++;
    request.current?.abort();
    cancelRenewal();
    intent.current = false;
    audio.current?.pause();
    audio.current?.removeAttribute('src');
    audio.current?.load();
    setPlaying(false);
    setBusy(false);
    setTime(0);
    setDuration(0);
    setPeaks([]);
    setTrack(null);
    setError('');
  }
  const stopForSessionChange = useEffectEvent(stop);
  useEffect(() => {
    let scope = session.scope();
    return session.listen(() => {
      if (scope !== session.scope()) {
        scope = session.scope();
        stopForSessionChange();
        setQueue([]);
        try {
          localStorage.removeItem('nocta-playback');
        } catch {
          /* Storage may be unavailable. */
        }
      }
    });
  }, []);
  useEffect(
    () => () => {
      cancelHistory();
      generation.current++;
      request.current?.abort();
      cancelRenewal();
      audio.current?.pause();
    },
    [],
  );
  useEffect(() => {
    if (audio.current) {
      audio.current.volume = volume;
      audio.current.muted = muted;
    }
    try {
      if (queue.length || volume !== 1)
        localStorage.setItem(
          'nocta-playback',
          JSON.stringify({ ids: queue.map((item) => item.id), volume }),
        );
      else localStorage.removeItem('nocta-playback');
    } catch {
      /* Private browsing remains usable. */
    }
  }, [queue, volume, muted]);
  async function fetchTicket(item, signal, prior, record = false) {
    const started = Date.now();
    const response = await authClient().request(
      'tracks_playback_ticket_create',
      {
        parameters: { id: item.id },
        signal,
        ...(prior && {
          payload: { ticket: new URL(prior.url).searchParams.get('ticket') },
        }),
        ...(record && { payload: { recently_played: true } }),
      },
    );
    if (
      !response.url ||
      !Number.isFinite(response.expires_in) ||
      response.expires_in <= 0
    )
      throw new Error('Invalid media response.');
    const lifetime = response.expires_in * 1000;
    return {
      url: streamUrl(item.id, response.url),
      expires: started + lifetime,
      refreshAt: started + lifetime - Math.min(10_000, lifetime / 5),
      lifetime,
      historyId: response.history_session,
      historyThreshold: response.history_threshold,
    };
  }
  function schedule(item, at, retried = false) {
    clearTimeout(renewal.current);
    renewal.current = setTimeout(
      () => {
        if (intent.current) void refreshTicket(item, { retried });
      },
      Math.max(0, at - Date.now()),
    );
  }
  function install(item, next, offset) {
    resetListeningSample();
    pendingSeek.current = offset;
    resume.current = intent.current;
    expiresAt.current = next?.expires ?? Infinity;
    audio.current.src = next?.url ?? streamUrl(item.id);
    audio.current.load();
    if (next) schedule(item, next.refreshAt);
  }
  function fail(failure, item) {
    intent.current = false;
    resume.current = false;
    audio.current.removeAttribute('src');
    audio.current.load();
    setPlaying(false);
    setBusy(false);
    setTrack(item);
    setRetryAt(
      Date.now() +
        (failure.waitSeconds ?? (failure.status === 429 ? 60 : 0)) * 1000,
    );
    setError(
      [401, 403, 404].includes(failure.status)
        ? 'Track unavailable.'
        : 'Playback unavailable. Check your connection and retry.',
    );
  }
  async function refreshTicket(item, { apply = null, retried = false } = {}) {
    if (!item || !audio.current?.getAttribute('src') || !ticket.current) return;
    if (renewalRequest.current) {
      if (apply) renewalRequest.current.apply = apply;
      return;
    }
    const prior = ticket.current;
    const currentTime = () => audio.current.currentTime || state.current.time;
    if (prior.url !== audio.current.src && Date.now() < prior.expires) {
      if (apply) install(item, prior, apply.offset ?? currentTime());
      return;
    }
    const proof = Date.now() < prior.expires + prior.lifetime ? prior : null;
    if (!apply && !proof) return;
    const task = { controller: new AbortController(), apply };
    renewalRequest.current = task;
    warmup.current = null;
    clearTimeout(renewal.current);
    const { signal } = task.controller;
    try {
      let next;
      try {
        next = await fetchTicket(item, signal, proof);
      } catch (failure) {
        if (!task.apply || !proof || failure.status !== 400 || signal.aborted)
          throw failure;
        next = await fetchTicket(item, signal);
      }
      if (signal.aborted) return;
      ticket.current = next;
      if (task.apply) install(item, next, task.apply.offset ?? currentTime());
    } catch (failure) {
      if (signal.aborted) return;
      if (!task.apply && ![401, 403, 404].includes(failure.status)) {
        // Warm-up failures leave the currently authorized media request alone.
        if (
          !retried &&
          (!failure.status || failure.status === 429 || failure.status >= 500)
        )
          schedule(
            item,
            Date.now() +
              (failure.waitSeconds ?? (failure.status === 429 ? 60 : 2)) * 1000,
            true,
          );
      } else {
        cancelRenewal();
        fail(failure, item);
      }
    } finally {
      if (renewalRequest.current === task) renewalRequest.current = null;
    }
  }
  function refreshIfDue() {
    const plan = warmup.current;
    if (!intent.current || !plan || renewalRequest.current) return;
    schedule(state.current.track, plan.at, plan.retried);
  }
  const refreshOnVisibility = useEffectEvent(refreshIfDue);
  useEffect(() => {
    function visible() {
      if (document.visibilityState === 'visible') refreshOnVisibility();
    }
    document.addEventListener('visibilitychange', visible);
    return () => document.removeEventListener('visibilitychange', visible);
  }, []);
  async function play(item, offset = 0) {
    if (!item || Date.now() < state.current.retryAt) return;
    listening.current = null;
    const version = ++generation.current;
    request.current?.abort();
    cancelRenewal();
    const controller = new AbortController();
    request.current = controller;
    const options = { parameters: { id: item.id }, signal: controller.signal };
    resume.current = false;
    audio.current.pause();
    setBusy(true);
    setError('');
    setPeaks([]);
    try {
      const detail = await authClient().request('tracks_retrieve', options);
      if (version !== generation.current) return;
      const next = session.read()
        ? await fetchTicket(
            item,
            controller.signal,
            null,
            detail.visibility === 'public' && detail.status === 'published',
          )
        : null;
      if (version !== generation.current) return;
      setTrack(detail);
      setTime(offset);
      setDuration(detail.duration || 0);
      setQueue((items) =>
        items.some((entry) => entry.id === detail.id)
          ? items.map((entry) => (entry.id === detail.id ? detail : entry))
          : [...items, detail].slice(-100),
      );
      listening.current = createListeningAttempt(next);
      ticket.current = next;
      intent.current = true;
      install(item, next, offset);
      void authClient()
        .request('tracks_waveform_retrieve', options)
        .then((data) => {
          if (version === generation.current && Array.isArray(data.peaks))
            setPeaks(
              data.peaks
                .filter((value) => Number.isFinite(value))
                .map((value) => Math.max(0, Math.min(1, value))),
            );
        })
        .catch(() => {
          /* Waveform is optional; the seek slider remains available. */
        });
    } catch (failure) {
      if (version !== generation.current || controller.signal.aborted) return;
      fail(failure, item);
    }
  }
  async function toggle() {
    if (!track) return;
    if (playing) {
      intent.current = false;
      resume.current = false;
      audio.current.pause();
    } else if (audio.current.getAttribute('src') && !error) {
      intent.current = true;
      if (Date.now() >= expiresAt.current) {
        await refreshTicket(track, { apply: {} });
        return;
      }
      try {
        await audio.current.play();
        refreshIfDue();
      } catch {
        intent.current = false;
        setError('Press play to continue playback.');
      }
    } else await play(track, audio.current.currentTime || time);
  }
  function seek(value) {
    if (!Number.isFinite(value) || !audio.current?.src) return;
    const next = Math.max(0, Math.min(duration, value));
    if (Date.now() >= expiresAt.current) {
      void refreshTicket(track, { apply: { offset: next } });
      return;
    }
    resetListeningSample();
    audio.current.currentTime = next;
    setTime(next);
  }
  function step(direction) {
    const next = adjacent(queue, track?.id, direction, repeat, shuffle);
    if (next) void play(next);
  }
  function enqueue(item, next = false) {
    setQueue((items) => {
      const clean = items.filter((entry) => entry.id !== item.id);
      if (next)
        clean.splice(
          Math.max(0, clean.findIndex((entry) => entry.id === track?.id) + 1),
          0,
          item,
        );
      else clean.push(item);
      return clean.slice(0, 100);
    });
  }
  const value = {
    queue,
    track,
    playing,
    busy,
    error,
    time,
    duration,
    volume,
    muted,
    repeat,
    shuffle,
    peaks,
    retryAt,
    play,
    toggle,
    seek,
    step,
    enqueue,
    setVolume,
    setMuted,
    setRepeat,
    setShuffle,
    remove(id) {
      if (track?.id === id) stop();
      setQueue((items) => items.filter((item) => item.id !== id));
    },
    move(id, direction) {
      setQueue((items) => {
        const result = [...items],
          index = result.findIndex((item) => item.id === id),
          target = index + direction;
        if (index >= 0 && target >= 0 && target < result.length)
          [result[index], result[target]] = [result[target], result[index]];
        return result;
      });
    },
    clear() {
      stop();
      setQueue([]);
    },
  };
  state.current = value;
  useEffect(() => {
    if (!('mediaSession' in navigator)) return;
    navigator.mediaSession.metadata =
      track && typeof MediaMetadata !== 'undefined'
        ? new MediaMetadata({
            title: track.title,
            artist: (track.artist_details || [])
              .map((item) => item.name)
              .join(', '),
          })
        : null;
    navigator.mediaSession.playbackState = playing ? 'playing' : 'paused';
    const handlers = {
      play: () => {
        if (!state.current.playing) void state.current.toggle();
      },
      pause: () => {
        intent.current = false;
        resume.current = false;
        audio.current.pause();
      },
      previoustrack: () => state.current.step(-1),
      nexttrack: () => state.current.step(1),
      seekto: (event) => state.current.seek(event.seekTime),
      seekbackward: (event) =>
        state.current.seek(
          audio.current.currentTime - (event.seekOffset || 10),
        ),
      seekforward: (event) =>
        state.current.seek(
          audio.current.currentTime + (event.seekOffset || 10),
        ),
    };
    for (const [name, handler] of Object.entries(handlers)) {
      try {
        navigator.mediaSession.setActionHandler(name, handler);
      } catch {
        /* Optional platform control. */
      }
    }
    return () => {
      for (const name of Object.keys(handlers)) {
        try {
          navigator.mediaSession.setActionHandler(name, null);
        } catch {
          /* Unsupported action. */
        }
      }
    };
  }, [track, playing]);
  return (
    <Context.Provider value={value}>
      {children}
      <audio
        ref={audio}
        preload="metadata"
        crossOrigin="anonymous"
        onLoadedMetadata={() => {
          if (Number.isFinite(audio.current.duration))
            setDuration(audio.current.duration);
          audio.current.currentTime = Math.min(
            pendingSeek.current,
            audio.current.duration || pendingSeek.current,
          );
          if (resume.current) {
            resume.current = false;
            void audio.current.play().catch(() => {
              intent.current = false;
              setBusy(false);
              setError('Press play to continue playback.');
            });
          }
        }}
        onSeeking={resetListeningSample}
        onTimeUpdate={() => {
          setTime(audio.current.currentTime);
          if (
            observeListening(
              listening.current,
              audio.current,
              performance.now(),
            )
          ) {
            const controller = new AbortController();
            historyRequests.current.add(controller);
            void recordListening(
              listening.current,
              cache,
              controller.signal,
            ).finally(() => historyRequests.current.delete(controller));
          }
        }}
        onPlaying={() => {
          resetListeningSample();
          setPlaying(true);
          setBusy(false);
          setError('');
        }}
        onPause={() => {
          resetListeningSample();
          setPlaying(false);
        }}
        onWaiting={() => {
          resetListeningSample();
          setBusy(true);
        }}
        onCanPlay={() => setBusy(false)}
        onEnded={() => {
          intent.current = false;
          if (repeat === 'one') void play(track);
          else step(1);
        }}
        onError={() => {
          resetListeningSample();
          if (!audio.current?.getAttribute('src')) return;
          if (
            intent.current &&
            ticket.current &&
            Date.now() >= expiresAt.current
          ) {
            void refreshTicket(track, { apply: {} });
            return;
          }
          intent.current = false;
          setBusy(false);
          setPlaying(false);
          setError(
            'Track unavailable or connection interrupted. Retry playback.',
          );
        }}
      />
    </Context.Provider>
  );
}
