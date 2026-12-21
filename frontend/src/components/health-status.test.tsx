import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { HealthStatus } from './health-status';

function mockBackend(readyStatus: number, checks?: Record<string, string>) {
  const fetchMock = vi.fn().mockImplementation((url: string) => Promise.resolve(
    url.endsWith('/ready')
      ? {
          ok: readyStatus === 200,
          status: readyStatus,
          json: async () => ({ status: readyStatus === 200 ? 'ok' : 'degraded', request_id: 'ready-test', checks }),
        }
      : { ok: true, status: 200, json: async () => ({ status: 'ok', request_id: 'live-test' }) },
  ));
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('HealthStatus', () => {
  afterEach(() => { cleanup(); vi.resetAllMocks(); vi.unstubAllGlobals(); });

  it('shows the loading state while checks are pending', () => {
    vi.stubGlobal('fetch', vi.fn().mockReturnValue(new Promise(() => undefined)));
    render(<HealthStatus />);
    expect(screen.getByText('Checking backend')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Checking…' })).toBeDisabled();
  });

  it('shows healthy after both backend checks pass', async () => {
    mockBackend(200, { database: 'ok', redis: 'ok' });
    render(<HealthStatus />);
    expect(await screen.findByText('Backend operational')).toBeInTheDocument();
    expect(screen.getByText('Both liveness and readiness checks passed.')).toBeInTheDocument();
  });

  it('shows degraded state and each dependency status', async () => {
    mockBackend(503, { database: 'ok', redis: 'unavailable' });
    render(<HealthStatus />);
    expect(await screen.findByText('Backend degraded')).toBeInTheDocument();
    expect(screen.getByText('database')).toBeInTheDocument();
    expect(screen.getByText('ok')).toBeInTheDocument();
    expect(screen.getByText('redis')).toBeInTheDocument();
    expect(screen.getByText('unavailable')).toBeInTheDocument();
  });

  it('shows unavailable state and lets the user refresh', async () => {
    const fetchMock = vi.fn().mockRejectedValue(new TypeError('Failed to fetch'));
    vi.stubGlobal('fetch', fetchMock);
    render(<HealthStatus />);
    expect(await screen.findByText('Backend unavailable')).toBeInTheDocument();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    fireEvent.click(screen.getByRole('button', { name: 'Refresh' }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(4));
  });
});
