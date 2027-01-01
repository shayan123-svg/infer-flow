import { describe, expect, it } from 'vitest';
import { simulateRouting } from './routing';

const base = { strategy: 'balanced' as const, maxLatencyMs: 3000, offline: [] };

describe('routing illustration', () => {
  it('changes the winner with the strategy', () => {
    expect(simulateRouting({ ...base, strategy: 'cheapest' }).ranked[0].name).toBe('sample-local');
    expect(simulateRouting({ ...base, strategy: 'fastest' }).ranked[0].name).toBe('sample-mini');
    expect(simulateRouting({ ...base, strategy: 'quality_first' }).ranked[0].name).toBe('sample-large');
  });

  it('applies hard limits before scoring', () => {
    const result = simulateRouting({ strategy: 'quality_first', maxLatencyMs: 1200, offline: ['openrouter'] });
    expect(result.ranked.map((c) => c.name)).toEqual(['sample-mini']);
    expect(result.rejected).toContainEqual({ name: 'sample-mid', reason: 'provider unavailable' });
    expect(result.rejected).toContainEqual({ name: 'sample-large', reason: 'over the latency limit' });
  });

  it('can leave no eligible model', () => {
    expect(simulateRouting({ ...base, maxLatencyMs: 100 }).ranked).toEqual([]);
  });
});
