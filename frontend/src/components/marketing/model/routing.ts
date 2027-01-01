/**
 * Browser illustration of `backend/app/services/routing/engine.py`:
 * hard limits first, then a weighted score. The candidates are made up.
 */
import type { ProviderId } from './gateway';

export type Strategy = 'balanced' | 'cheapest' | 'fastest' | 'quality_first';

export type Candidate = {
  name: string;
  provider: ProviderId;
  quality: number;
  cost: number;
  latencyMs: number;
  reliability: number;
};

export const CANDIDATES: Candidate[] = [
  { name: 'sample-local', provider: 'ollama', quality: 0.55, cost: 0, latencyMs: 1800, reliability: 0.95 },
  { name: 'sample-mini', provider: 'openai_compatible', quality: 0.68, cost: 0.4, latencyMs: 600, reliability: 0.99 },
  { name: 'sample-large', provider: 'gemini', quality: 0.95, cost: 6, latencyMs: 1500, reliability: 0.98 },
  { name: 'sample-mid', provider: 'openrouter', quality: 0.82, cost: 2, latencyMs: 1100, reliability: 0.97 },
];

/* quality, cost, latency, reliability — same values as the backend */
const WEIGHTS: Record<Strategy, [number, number, number, number]> = {
  balanced: [0.35, 0.3, 0.2, 0.15],
  cheapest: [0, 1, 0, 0],
  fastest: [0, 0, 1, 0],
  quality_first: [1, 0, 0, 0],
};

export type RoutingInput = { strategy: Strategy; maxLatencyMs: number; offline: ProviderId[] };

export type RoutingResult = {
  ranked: Array<Candidate & { score: number }>;
  rejected: Array<{ name: string; reason: string }>;
};

function normalise(value: number, all: number[]): number {
  const low = Math.min(...all);
  const span = Math.max(...all) - low;
  return span === 0 ? 0 : (value - low) / span;
}

function rejectionReason(candidate: Candidate, { maxLatencyMs, offline }: RoutingInput): string | null {
  if (offline.includes(candidate.provider)) return 'provider unavailable';
  if (candidate.latencyMs > maxLatencyMs) return 'over the latency limit';
  return null;
}

export function simulateRouting(input: RoutingInput, candidates: Candidate[] = CANDIDATES): RoutingResult {
  const eligible = candidates.filter((c) => !rejectionReason(c, input));
  const rejected = candidates.flatMap((c) => {
    const reason = rejectionReason(c, input);
    return reason ? [{ name: c.name, reason }] : [];
  });
  const [wq, wc, wl, wr] = WEIGHTS[input.strategy];
  const costs = eligible.map((c) => c.cost);
  const latencies = eligible.map((c) => c.latencyMs);
  const ranked = eligible
    .map((c) => ({ ...c, score: wq * c.quality - wc * normalise(c.cost, costs) - wl * normalise(c.latencyMs, latencies) + wr * c.reliability }))
    .sort((a, b) => b.score - a.score || a.name.localeCompare(b.name));
  return { ranked, rejected };
}
