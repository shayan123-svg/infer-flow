import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { HealthStatus } from './health-status';

vi.mock('@/lib/health', () => ({ checkBackendHealth: vi.fn() }));
import { checkBackendHealth } from '@/lib/health';
const mockedCheck = vi.mocked(checkBackendHealth);

describe('HealthStatus', () => {
  afterEach(() => { cleanup(); vi.resetAllMocks(); });

  it('shows the loading state while checks are pending', () => {
    mockedCheck.mockReturnValue(new Promise(() => undefined));
    render(<HealthStatus />);
    expect(screen.getByText('Checking backend')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Checking…' })).toBeDisabled();
  });

  it('shows healthy after both backend checks pass', async () => {
    mockedCheck.mockResolvedValue({ state: 'healthy', checkedAt: new Date('2026-01-01T00:00:00Z') });
    render(<HealthStatus />);
    expect(await screen.findByText('Backend operational')).toBeInTheDocument();
    expect(screen.getByText('Both liveness and readiness checks passed.')).toBeInTheDocument();
  });

  it('shows degraded state and each dependency status', async () => {
    mockedCheck.mockResolvedValue({ state: 'degraded', checkedAt: new Date(), dependencies: [{ name: 'database', status: 'unavailable', detail: 'offline' }] });
    render(<HealthStatus />);
    expect(await screen.findByText('Backend degraded')).toBeInTheDocument();
    expect(screen.getByText('database')).toBeInTheDocument();
    expect(screen.getByText('unavailable: offline')).toBeInTheDocument();
  });

  it('shows unavailable state and lets the user refresh', async () => {
    mockedCheck.mockResolvedValue({ state: 'unavailable', checkedAt: new Date(), message: 'Could not reach the backend.' });
    render(<HealthStatus />);
    expect(await screen.findByText('Backend unavailable')).toBeInTheDocument();
    await waitFor(() => expect(mockedCheck).toHaveBeenCalledTimes(1));
    fireEvent.click(screen.getByRole('button', { name: 'Refresh' }));
    await waitFor(() => expect(mockedCheck).toHaveBeenCalledTimes(2));
  });
});
