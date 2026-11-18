import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { authClient } from '../../authentication/client';
import { session } from '../../authentication/session';
import { Action } from '../../components/Action';
import { Field } from '../../components/Fields';
import {
  bytes,
  current,
  problem,
  studioKey,
  useWriteGate,
  validateMetadata,
} from './data';
export function MetadataForm({ track, account, scope, settings, onSaved }) {
  const [values, setValues] = useState({
    title: track?.title || '',
    description: track?.description || '',
    genre: track?.genre || '',
    tags: (track?.tags || []).join(', '),
    visibility: track?.visibility || 'private',
  });
  const [artists, setArtists] = useState(track?.artist_details || []);
  const [search, setSearch] = useState('');
  const [term, setTerm] = useState('');
  useEffect(() => {
    const timer = setTimeout(() => setTerm(search.trim()), 300);
    return () => clearTimeout(timer);
  }, [search]);
  const found = useQuery({
    queryKey: [...studioKey(scope), 'credit-search', term],
    enabled: term.length >= 2,
    retry: false,
    queryFn: ({ signal }) =>
      authClient().request('search_list', {
        query: { q: term, type: 'artist', page_size: 10 },
        signal,
      }),
  });
  const [artwork, setArtwork] = useState(null);
  const [preview, setPreview] = useState('');
  const [busy, setBusy] = useState(false);
  const [validation, setValidation] = useState('');
  const [uncertain, setUncertain] = useState(false);
  const [createdId, setCreatedId] = useState(track?.id || null);
  const gate = useWriteGate();
  const lock = useRef(false);
  const created = useRef(track?.id || null);
  const artworkSelection = useRef(0);
  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview);
    },
    [preview],
  );
  const change = (name, value) =>
    setValues((old) => ({ ...old, [name]: value }));
  async function selectArtwork(file) {
    const selection = ++artworkSelection.current;
    setValidation('');
    setArtwork(null);
    setPreview('');
    if (!file) {
      setArtwork(null);
      setPreview('');
      return;
    }
    if (
      !['image/jpeg', 'image/png', 'image/webp'].includes(file.type) ||
      file.size > settings.max_artwork_bytes
    ) {
      setValidation(
        `Use JPEG, PNG or WebP up to ${bytes(settings.max_artwork_bytes)}.`,
      );
      return;
    }
    try {
      const bitmap = await createImageBitmap(file);
      const valid = bitmap.width * bitmap.height <= settings.max_artwork_pixels;
      bitmap.close();
      if (!valid) throw new Error();
      current(scope);
      if (selection !== artworkSelection.current) return;
      setArtwork(file);
      setPreview(URL.createObjectURL(file));
    } catch {
      if (selection !== artworkSelection.current) return;
      setValidation(
        'Choose a valid image within the configured dimension limit.',
      );
    }
  }
  async function submit(event) {
    event.preventDefault();
    if (lock.current || gate.wait || uncertain) return;
    const invalid = validateMetadata(values);
    if (invalid) {
      setValidation(invalid);
      return;
    }
    lock.current = true;
    setBusy(true);
    gate.setError(null);
    setValidation('');
    let savedMetadata = false;
    try {
      current(scope);
      const payload = {
        title: values.title.trim(),
        description: values.description,
        genre: values.genre.trim().toLowerCase(),
        tags: values.tags
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean),
        artists: artists.map((a) => a.id),
        visibility: track ? values.visibility : 'private',
        ...(!track ? { status: 'draft' } : {}),
      };
      const result = await authClient().request(
        created.current ? 'tracks_partial_update' : 'tracks_create',
        { parameters: created.current ? { id: created.current } : {}, payload },
      );
      current(scope);
      created.current = result.id;
      setCreatedId(result.id);
      savedMetadata = true;
      let saved = result;
      if (artwork) {
        const form = new FormData();
        form.append('artwork', artwork);
        saved = await authClient().request('tracks_partial_update', {
          parameters: { id: result.id },
          payload: form,
        });
        current(scope);
      }
      await onSaved(saved, !!artwork);
    } catch (error) {
      if (session.scope() !== scope) return;
      gate.setError(error);
      if (!created.current && (!error.status || error.status >= 500))
        setUncertain(true);
      if (savedMetadata)
        setValidation(
          'Metadata was saved. Artwork was not confirmed; you can retry without creating another draft.',
        );
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  return (
    <form className="studio-form" onSubmit={submit}>
      <Field
        label="Track title"
        required
        maxLength={200}
        value={values.title}
        onChange={(e) => change('title', e.target.value)}
      />
      <label>
        Description
        <textarea
          rows={4}
          maxLength={10000}
          value={values.description}
          onChange={(e) => change('description', e.target.value)}
        />
      </label>
      <Field
        label="Genre"
        maxLength={80}
        value={values.genre}
        onChange={(e) => change('genre', e.target.value)}
      />
      <Field
        label="Tags"
        help="Separate up to 20 tags with commas. Each tag can contain up to 40 characters."
        value={values.tags}
        onChange={(e) => change('tags', e.target.value)}
      />
      {track ? (
        <label>
          Visibility
          <select
            value={values.visibility}
            onChange={(e) => change('visibility', e.target.value)}
          >
            <option value="private">Private</option>
            <option value="public">Public</option>
          </select>
        </label>
      ) : (
        <p className="muted">
          New tracks start as private drafts. Choose visibility after saving.
        </p>
      )}
      <fieldset>
        <legend>Artist credits</legend>
        <p className="muted">
          Credit is attribution. Only the owner can edit or upload.
        </p>
        <div className="studio-credit">
          {artists.map((a) => (
            <Action
              key={a.id}
              tone="outline"
              disabled={busy}
              onClick={() =>
                setArtists((old) => old.filter((x) => x.id !== a.id))
              }
            >
              Remove {a.name || a.username}
            </Action>
          ))}
        </div>
        {!artists.some((a) => a.id === account.id) && artists.length < 20 && (
          <Action
            tone="outline"
            onClick={() =>
              setArtists((old) => [
                ...old,
                { id: account.id, name: account.username },
              ])
            }
          >
            Credit yourself
          </Action>
        )}
        <Field
          label="Find credited artists"
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          help="Search existing public artist identities."
        />
        {found.isError && (
          <p role="alert">Artist search is unavailable. Try again later.</p>
        )}
        {(found.data?.results || [])
          .filter((a) => !artists.some((x) => x.id === a.entity_id))
          .map((a) => (
            <Action
              key={a.entity_id}
              tone="outline"
              disabled={artists.length >= 20 || busy}
              onClick={() =>
                setArtists((old) => [
                  ...old,
                  { id: a.entity_id, name: a.label },
                ])
              }
            >
              Credit {a.label}
            </Action>
          ))}
      </fieldset>
      <label>
        Track artwork
        <input
          type="file"
          accept="image/jpeg,image/png,image/webp"
          disabled={busy}
          onChange={(e) => selectArtwork(e.target.files?.[0])}
        />
      </label>
      {preview && (
        <div>
          <img
            className="studio-artwork"
            src={preview}
            alt="Selected artwork preview"
          />
          <p className="muted">Selected artwork, not yet saved.</p>
          <Action
            tone="outline"
            onClick={() => {
              setArtwork(null);
              setPreview('');
            }}
          >
            Clear selection
          </Action>
        </div>
      )}
      {validation && <p role="alert">{validation}</p>}
      {gate.error && <p role="alert">{problem(gate.error)}</p>}
      {uncertain && (
        <Link to="/studio/tracks">
          Check My Tracks before creating another draft
        </Link>
      )}
      <Action type="submit" disabled={busy || gate.wait > 0 || uncertain}>
        {busy
          ? 'Saving…'
          : gate.wait
            ? `Try again in ${gate.wait}s`
            : track
              ? 'Save metadata'
              : createdId
                ? 'Save draft changes'
                : 'Create private draft'}
      </Action>
    </form>
  );
}
