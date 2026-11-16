import { createContext, useContext, useEffect, useRef, useState } from 'react';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { adjacent, readPreferences, streamUrl } from './media';
const Context = createContext(null);
export const usePlayer = () => useContext(Context);
export function PlayerProvider({ children }) {
  const audio = useRef(null),
    request = useRef(null),
    renewal = useRef(null),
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
  function stop() {
    generation.current++;
    request.current?.abort();
    clearTimeout(renewal.current);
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
  useEffect(() => {
    let scope = session.scope();
    return session.listen(() => {
      if (scope !== session.scope()) {
        scope = session.scope();
        stop();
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
      generation.current++;
      request.current?.abort();
      clearTimeout(renewal.current);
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
  async function play(item, offset = 0, renewing = false) {
    if (!item || Date.now() < state.current.retryAt) return;
    const version = ++generation.current;
    request.current?.abort();
    clearTimeout(renewal.current);
    const controller = new AbortController();
    request.current = controller;
    const options = { parameters: { id: item.id }, signal: controller.signal };
    const desired = renewing ? intent.current : true;
    resume.current = false;
    audio.current.pause();
    setBusy(true);
    setError('');
    setPeaks([]);
    try {
      const detail = await authClient().request('tracks_retrieve', options);
      if (version !== generation.current) return;
      let url = streamUrl(item.id),
        lifetime;
      if (session.read()) {
        const ticket = await authClient().request(
          'tracks_playback_ticket_create',
          options,
        );
        url = streamUrl(item.id, ticket.url);
        if (!Number.isFinite(ticket.expires_in) || ticket.expires_in <= 0)
          throw new Error('Invalid media response.');
        lifetime = ticket.expires_in;
      }
      if (version !== generation.current) return;
      setTrack(detail);
      setTime(offset);
      setDuration(detail.duration || 0);
      setQueue((items) =>
        items.some((entry) => entry.id === detail.id)
          ? items.map((entry) => (entry.id === detail.id ? detail : entry))
          : [...items, detail].slice(-100),
      );
      pendingSeek.current = offset;
      resume.current = desired;
      intent.current = desired;
      expiresAt.current = lifetime ? Date.now() + lifetime * 1000 : Infinity;
      audio.current.src = url;
      audio.current.load();
      if (lifetime)
        renewal.current = setTimeout(
          () => {
            const current = state.current;
            if (current.track?.id === item.id && intent.current)
              void play(current.track, audio.current.currentTime, true);
          },
          Math.max(1000, (lifetime - Math.min(10, lifetime / 5)) * 1000),
        );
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
      audio.current.removeAttribute('src');
      audio.current.load();
      setPlaying(false);
      setBusy(false);
      setTrack(item);
      intent.current = false;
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
  }
  async function toggle() {
    if (!track) return;
    if (playing) {
      intent.current = false;
      audio.current.pause();
    } else if (
      audio.current.getAttribute('src') &&
      !error &&
      Date.now() < expiresAt.current - 10000
    ) {
      intent.current = true;
      try {
        await audio.current.play();
      } catch {
        intent.current = false;
        setError('Press play to continue playback.');
      }
    } else await play(track, audio.current.currentTime || time);
  }
  function seek(value) {
    if (!Number.isFinite(value) || !audio.current?.src) return;
    const next = Math.max(0, Math.min(duration, value));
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
        onTimeUpdate={() => setTime(audio.current.currentTime)}
        onPlaying={() => {
          setPlaying(true);
          setBusy(false);
          setError('');
        }}
        onPause={() => setPlaying(false)}
        onWaiting={() => setBusy(true)}
        onCanPlay={() => setBusy(false)}
        onEnded={() => {
          intent.current = false;
          if (repeat === 'one') void play(track);
          else step(1);
        }}
        onError={() => {
          if (!audio.current?.getAttribute('src')) return;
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
