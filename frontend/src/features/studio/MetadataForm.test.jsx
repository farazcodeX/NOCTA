import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { createQueryCache } from '../../application/query';
import { session } from '../../authentication/session';
import { MetadataForm } from './MetadataForm';
const request = vi.hoisted(() => vi.fn());
vi.mock('../../authentication/client', () => ({
  authClient: () => ({ request }),
}));
beforeEach(() => {
  session.forget();
  session.set({ access: 'test', refresh: 'test' });
  request.mockReset();
});
afterEach(() => vi.unstubAllGlobals());
function form(onSaved = vi.fn()) {
  return render(
    <QueryClientProvider client={createQueryCache()}>
      <MemoryRouter>
        <MetadataForm
          scope={session.scope()}
          account={{ id: 'owner', username: 'artist' }}
          settings={{ max_artwork_bytes: 100000, max_artwork_pixels: 16000000 }}
          onSaved={onSaved}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
describe('creator metadata safety', () => {
  it('locks duplicate creates and always creates a private draft', async () => {
    let finish;
    request.mockImplementation(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    );
    const saved = vi.fn();
    form(saved);
    await userEvent.type(screen.getByLabelText('Track title'), 'Quiet current');
    await userEvent.dblClick(
      screen.getByRole('button', { name: 'Create private draft' }),
    );
    expect(request).toHaveBeenCalledTimes(1);
    expect(request.mock.calls[0][1].payload).toMatchObject({
      visibility: 'private',
      status: 'draft',
      title: 'Quiet current',
    });
    finish({ id: 'new' });
    await waitFor(() =>
      expect(saved).toHaveBeenCalledWith({ id: 'new' }, false),
    );
  });
  it('blocks blind re-creation after an ambiguous network failure', async () => {
    request.mockRejectedValue(new TypeError('network'));
    form();
    await userEvent.type(screen.getByLabelText('Track title'), 'Quiet');
    await userEvent.click(
      screen.getByRole('button', { name: 'Create private draft' }),
    );
    expect(
      await screen.findByRole('link', { name: /Check My Tracks/ }),
    ).toBeVisible();
    expect(
      screen.getByRole('button', { name: 'Create private draft' }),
    ).toBeDisabled();
    expect(request).toHaveBeenCalledTimes(1);
  });
  it('retries artwork on the saved draft and revokes preview URLs', async () => {
    vi.stubGlobal(
      'createImageBitmap',
      vi.fn(async () => ({ width: 20, height: 20, close: vi.fn() })),
    );
    vi.stubGlobal(
      'URL',
      class extends URL {
        static createObjectURL = vi.fn(() => 'blob:preview');
        static revokeObjectURL = vi.fn();
      },
    );
    request
      .mockResolvedValueOnce({ id: 'created' })
      .mockRejectedValueOnce({
        status: 400,
        details: { artwork: ['Try another image'] },
      })
      .mockResolvedValue({ id: 'created' });
    const saved = vi.fn();
    const view = form(saved);
    await userEvent.type(screen.getByLabelText('Track title'), 'Quiet');
    await userEvent.upload(
      screen.getByLabelText('Track artwork'),
      new File(['png'], 'art.png', { type: 'image/png' }),
    );
    await userEvent.click(
      screen.getByRole('button', { name: 'Create private draft' }),
    );
    expect(await screen.findByText(/Metadata was saved/)).toBeVisible();
    await userEvent.click(
      screen.getByRole('button', { name: 'Save draft changes' }),
    );
    await waitFor(() =>
      expect(saved).toHaveBeenCalledWith({ id: 'created' }, true),
    );
    expect(request.mock.calls.map(([op]) => op)).toEqual([
      'tracks_create',
      'tracks_partial_update',
      'tracks_partial_update',
      'tracks_partial_update',
    ]);
    view.unmount();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:preview');
  });
});
