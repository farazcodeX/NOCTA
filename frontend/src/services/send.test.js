import { afterEach, describe, expect, it, vi } from 'vitest';
import { sendRequest } from './send';
import { makeAuthClient } from '../authentication/client';
import { makeSession } from '../authentication/session';
class Transfer {
  static instances = [];
  constructor() {
    this.upload = {};
    this.headers = new Headers();
    Transfer.instances.push(this);
  }
  open(method, url) {
    this.method = method;
    this.url = url;
  }
  setRequestHeader(key, value) {
    this.headers.set(key, value);
  }
  send(body) {
    this.body = body;
  }
  abort() {
    this.onabort();
  }
  getAllResponseHeaders() {
    return 'content-type: application/json\r\nretry-after: 90';
  }
  finish(status, data, origin) {
    this.status = status;
    this.responseText = JSON.stringify(data);
    this.responseURL = origin || this.url;
    this.onload();
  }
}
afterEach(() => {
  Transfer.instances = [];
  vi.unstubAllGlobals();
});
describe('multipart transport through the existing authenticated API policy', () => {
  it('reports actual byte events, leaves multipart boundaries to the browser and never uses cookies', async () => {
    vi.stubGlobal('XMLHttpRequest', Transfer);
    const progress = vi.fn();
    const form = new FormData();
    form.append('file', new Blob(['audio']), 'x.mp3');
    const task = sendRequest(new URL('https://api.example/upload/'), {
      method: 'PUT',
      headers: new Headers({ Authorization: 'Bearer access' }),
      body: form,
      onUploadProgress: progress,
    });
    const xhr = Transfer.instances[0];
    expect(xhr.withCredentials).toBe(false);
    expect(xhr.headers.has('content-type')).toBe(false);
    expect(xhr.body).toBe(form);
    xhr.upload.onprogress({ loaded: 2, total: 5, lengthComputable: true });
    xhr.upload.onprogress({ loaded: 3, total: 0, lengthComputable: false });
    expect(progress.mock.calls).toEqual([
      [{ loaded: 2, total: 5 }],
      [{ loaded: 3, total: null }],
    ]);
    xhr.finish(200, { state: 'uploaded' });
    expect(await (await task).json()).toEqual({ state: 'uploaded' });
  });
  it('aborts without inventing completion and rejects a foreign redirect', async () => {
    vi.stubGlobal('XMLHttpRequest', Transfer);
    const controller = new AbortController();
    const options = {
      method: 'PUT',
      headers: new Headers(),
      onUploadProgress: () => {},
      signal: controller.signal,
    };
    const task = sendRequest(new URL('https://api.example/upload/'), options);
    controller.abort();
    await expect(task).rejects.toMatchObject({ name: 'AbortError' });
    const foreign = sendRequest(new URL('https://api.example/upload/'), {
      ...options,
      signal: undefined,
    });
    Transfer.instances[1].finish(200, {}, 'https://foreign.example/');
    await expect(foreign).rejects.toThrow(/trusted/);
  });
  it('refreshes a 401 once and preserves the same multipart payload and progress callback', async () => {
    vi.stubGlobal('XMLHttpRequest', Transfer);
    const credentials = makeSession();
    credentials.set({ access: 'old', refresh: 'rotation' });
    const fetch = vi.fn(async () =>
      Response.json({ access: 'new', refresh: 'next' }),
    );
    vi.stubGlobal('fetch', fetch);
    const client = makeAuthClient({
      origin: 'https://api.example',
      credentials,
    });
    const form = new FormData();
    form.append('file', new Blob(['audio']), 'x.mp3');
    const progress = vi.fn();
    const task = client.request('uploads_content_update', {
      parameters: { id: 'test-id' },
      payload: form,
      onUploadProgress: progress,
    });
    Transfer.instances[0].finish(401, { error: { message: 'expired' } });
    await vi.waitFor(() => expect(Transfer.instances).toHaveLength(2));
    expect(Transfer.instances[1].headers.get('authorization')).toBe(
      'Bearer new',
    );
    expect(Transfer.instances[1].body).toBe(form);
    Transfer.instances[1].finish(200, { state: 'uploaded' });
    expect(await task).toEqual({ state: 'uploaded' });
    expect(fetch).toHaveBeenCalledTimes(1);
  });
  it('decodes real rate errors through the shared failure envelope and restricts progress to upload content', async () => {
    vi.stubGlobal('XMLHttpRequest', Transfer);
    const credentials = makeSession();
    credentials.set({ access: 'a', refresh: 'b' });
    const client = makeAuthClient({
      origin: 'https://api.example',
      credentials,
    });
    const task = client.request('uploads_content_update', {
      parameters: { id: 'x' },
      payload: new FormData(),
      onUploadProgress: () => {},
    });
    Transfer.instances[0].finish(429, {
      error: { code: 'throttled', message: 'Wait' },
    });
    await expect(task).rejects.toMatchObject({ status: 429, waitSeconds: 90 });
    await expect(
      client.request('tracks_create', {
        payload: { title: 'x' },
        onUploadProgress: () => {},
      }),
    ).rejects.toThrow();
  });
});
