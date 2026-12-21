export type DependencyStatus = {
  name: string;
  status: string;
  detail?: string;
};

export type HealthSnapshot =
  | { state: 'healthy'; checkedAt: Date }
  | { state: 'degraded'; checkedAt: Date; dependencies: DependencyStatus[] }
  | { state: 'unavailable'; checkedAt: Date; message: string };

const apiBaseUrl = (process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8000').replace(/\/$/, '');

function readDependencies(payload: unknown): DependencyStatus[] {
  if (!payload || typeof payload !== 'object') return [];
  const record = payload as Record<string, unknown>;
  const nested = record.detail && typeof record.detail === 'object'
    ? record.detail as Record<string, unknown>
    : undefined;
  const candidate = record.checks ?? record.dependencies ?? nested?.checks ?? nested?.dependencies;
  if (!candidate || typeof candidate !== 'object') return [];
  return Object.entries(candidate).map(([name, value]) => {
    if (typeof value === 'string') return { name, status: value };
    if (value && typeof value === 'object') {
      const dep = value as Record<string, unknown>;
      return {
        name,
        status: typeof dep.status === 'string' ? dep.status : 'unknown',
        detail: typeof dep.detail === 'string' ? dep.detail : undefined,
      };
    }
    return { name, status: 'unknown' };
  });
}

export async function checkBackendHealth(): Promise<HealthSnapshot> {
  const checkedAt = new Date();
  try {
    const [liveResponse, readyResponse] = await Promise.all([
      fetch(`${apiBaseUrl}/health/live`, { cache: 'no-store' }),
      fetch(`${apiBaseUrl}/health/ready`, { cache: 'no-store' }),
    ]);
    if (!liveResponse.ok) {
      return { state: 'unavailable', checkedAt, message: `Liveness check returned HTTP ${liveResponse.status}.` };
    }
    if (readyResponse.status === 503) {
      let dependencies: DependencyStatus[] = [];
      try { dependencies = readDependencies(await readyResponse.json()); } catch { /* body may be empty */ }
      return { state: 'degraded', checkedAt, dependencies };
    }
    if (!readyResponse.ok) {
      return { state: 'unavailable', checkedAt, message: `Readiness check returned HTTP ${readyResponse.status}.` };
    }
    return { state: 'healthy', checkedAt };
  } catch {
    return { state: 'unavailable', checkedAt, message: 'Could not reach the backend. Check that the API is running and try again.' };
  }
}
