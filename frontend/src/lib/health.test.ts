import { describe, expect, it, vi, afterEach } from 'vitest';
import { checkBackendHealth } from './health';

describe('checkBackendHealth', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('reports healthy only when liveness and readiness both pass', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, status: 200 }));
    await expect(checkBackendHealth()).resolves.toMatchObject({ state: 'healthy' });
    expect(fetch).toHaveBeenCalledTimes(2);
    expect(fetch).toHaveBeenCalledWith('http://127.0.0.1:8000/health/live', { cache: 'no-store' });
    expect(fetch).toHaveBeenCalledWith('http://127.0.0.1:8000/health/ready', { cache: 'no-store' });
  });

  it('reports degraded readiness and includes dependency details from a 503', async () => {
    vi.stubGlobal('fetch', vi.fn().mockImplementation((url: string) => Promise.resolve(
      url.endsWith('/ready')
        ? { ok: false, status: 503, json: async () => ({ dependencies: { database: { status: 'unavailable', detail: 'connection refused' }, redis: 'ok' } }) }
        : { ok: true, status: 200 },
    )));
    await expect(checkBackendHealth()).resolves.toMatchObject({
      state: 'degraded', dependencies: [
        { name: 'database', status: 'unavailable', detail: 'connection refused' },
        { name: 'redis', status: 'ok' },
      ],
    });
  });

  it('reports unavailable when the backend cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
    await expect(checkBackendHealth()).resolves.toMatchObject({ state: 'unavailable', message: expect.stringContaining('Could not reach') });
  });

  it('reports unavailable when a health endpoint returns an unexpected error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockImplementation((url: string) => Promise.resolve(
      url.endsWith('/live') ? { ok: true, status: 200 } : { ok: false, status: 500 },
    )));
    await expect(checkBackendHealth()).resolves.toMatchObject({ state: 'unavailable', message: expect.stringContaining('HTTP 500') });
  });
});
