import { describe, it, expect } from 'vitest';
import {
  pollDelay,
  validateAudio,
  validateMetadata,
  activeRestriction,
  problem,
} from './data';
import { RequestFailure } from '../../services/failure';
describe('creator validation and conservative status polling', () => {
  it('stops terminal, hidden and offline polling and backs off pending work', () => {
    for (const value of ['ready', 'failed', 'rejected', 'cancelled', 'expired'])
      expect(pollDelay({ data: { state: value } })).toBe(false);
    expect(pollDelay({ data: { state: 'processing' } }, false)).toBe(false);
    expect(pollDelay({ data: { state: 'queued' } }, true, 0)).toBe(15000);
    expect(pollDelay({ data: { state: 'processing' } }, true, 1)).toBe(30000);
    expect(pollDelay({ data: { state: 'processing' } }, true, 8)).toBe(300000);
  });
  it('honors actual Retry-After beyond the normal poll cap', () => {
    const failure = new RequestFailure({ status: 429, waitSeconds: 3600 });
    expect(pollDelay({ error: failure }, true, 0)).toBeGreaterThan(3599000);
  });
  it('checks original size and format without pretending to decode a file', () => {
    const settings = { max_audio_bytes: 100 };
    expect(validateAudio(null, settings)).toMatch(/nonempty/);
    expect(validateAudio({ name: 'x.exe', size: 10 }, settings)).toMatch(
      /Choose MP3/,
    );
    expect(validateAudio({ name: 'x.wav', size: 101 }, settings)).toMatch(
      /limit/,
    );
    expect(validateAudio({ name: 'x.MP3', size: 100 }, settings)).toBe('');
  });
  it('validates backend metadata boundaries and account/content restriction expiry', () => {
    const valid = {
      title: 'Night',
      description: '',
      genre: 'Ambient',
      tags: 'night, quiet',
    };
    expect(validateMetadata(valid)).toBe('');
    for (const values of [
      { title: ' ' },
      { title: 'x'.repeat(201) },
      { description: 'x'.repeat(10001) },
      { genre: 'x'.repeat(81) },
      { tags: 'x'.repeat(41) },
      { tags: Array(21).fill('x').join(',') },
    ])
      expect(validateMetadata({ ...valid, ...values })).not.toBe('');
    expect(
      activeRestriction([{ kind: 'upload', ended_at: null }], 'upload'),
    ).toBe(true);
    expect(
      activeRestriction([{ kind: 'upload', ended_at: '2026-01-01' }], 'upload'),
    ).toBe(false);
    expect(
      activeRestriction(
        [{ kind: 'upload', expires_at: '2000-01-01' }],
        'upload',
      ),
    ).toBe(false);
    expect(
      activeRestriction([{ kind: 'hide', track: 'other' }], 'hide', 'mine'),
    ).toBe(false);
    expect(activeRestriction([{ kind: 'interaction' }], 'upload')).toBe(false);
    expect(
      activeRestriction(
        [{ kind: 'quarantine', track: 'mine' }],
        'hide',
        'mine',
      ),
    ).toBe(true);
    expect(problem({ status: 409 })).toMatch(/Refresh/);
    expect(problem({ name: 'AbortError' })).toMatch(/Check the server session/);
  });
});
