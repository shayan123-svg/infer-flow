/** Sample figures, shaped like the `/api/v1/analytics/overview` response. Not measurements. */
export const DEMO_WINDOWS = {
  day: { label: 'Last 24 hours', requests: 2400, failed: 18, cacheHits: 312, gatewayMs: 640, tokens: 1_850_000, cost: 4.2 },
  week: { label: 'Last 7 days', requests: 15800, failed: 97, cacheHits: 2212, gatewayMs: 655, tokens: 12_100_000, cost: 27.9 },
} as const;

export type DemoWindow = keyof typeof DEMO_WINDOWS;
