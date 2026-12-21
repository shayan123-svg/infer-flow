'use client';

import { useCallback, useEffect, useState } from 'react';
import { checkBackendHealth, type HealthSnapshot } from '@/lib/health';

type ViewState = HealthSnapshot | { state: 'loading' };

export function HealthStatus() {
  const [health, setHealth] = useState<ViewState>({ state: 'loading' });
  const refresh = useCallback(async () => {
    setHealth({ state: 'loading' });
    setHealth(await checkBackendHealth());
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const labels: Record<ViewState['state'], string> = {
    loading: 'Checking backend', healthy: 'Backend operational', degraded: 'Backend degraded', unavailable: 'Backend unavailable',
  };

  return (
    <section className="health-panel" aria-labelledby="health-heading" aria-live="polite">
      <div className="section-heading">
        <div>
          <p className="eyebrow">System connection</p>
          <h2 id="health-heading">Backend health</h2>
        </div>
        <button className="refresh-button" type="button" onClick={() => void refresh()} disabled={health.state === 'loading'}>
          {health.state === 'loading' ? 'Checking…' : 'Refresh'}
        </button>
      </div>
      <div className={`health-result health-${health.state}`}>
        <span className="status-mark" aria-hidden="true" />
        <div>
          <strong>{labels[health.state]}</strong>
          {health.state === 'loading' && <p>Contacting the liveness and readiness endpoints.</p>}
          {health.state === 'healthy' && <p>Both liveness and readiness checks passed.</p>}
          {health.state === 'unavailable' && <p>{health.message}</p>}
          {health.state === 'degraded' && (
            <div>
              <p>The API is responding, but one or more required services are not ready.</p>
              {health.dependencies.length > 0 && <ul className="dependency-list">{health.dependencies.map((dependency) => (
                <li key={dependency.name}><span>{dependency.name}</span><span>{dependency.status}{dependency.detail ? `: ${dependency.detail}` : ''}</span></li>
              ))}</ul>}
              {health.dependencies.length === 0 && <p>Dependency details were not included by the API.</p>}
            </div>
          )}
        </div>
      </div>
      {health.state !== 'loading' && 'checkedAt' in health && <p className="checked-at">Last checked {health.checkedAt.toLocaleTimeString()}</p>}
    </section>
  );
}
