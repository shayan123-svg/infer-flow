/** Shared state for both gateway renderers (3D and SVG). */
export const PROVIDERS = [
  { id: 'openai_compatible', label: 'OpenAI-compatible', detail: 'Any server that speaks the OpenAI chat API. You supply the base URL and, if it needs one, a key.' },
  { id: 'gemini', label: 'Google Gemini', detail: 'Native adapter for the Gemini API, using your own key.' },
  { id: 'openrouter', label: 'OpenRouter', detail: 'One key for many hosted model families, including Anthropic models.' },
  { id: 'ollama', label: 'Ollama (local)', detail: 'Models running on your own hardware. No provider key needed.' },
] as const;

export type ProviderId = (typeof PROVIDERS)[number]['id'];

export type SectionId = 'hero' | 'connectivity' | 'security' | 'routing' | 'caching' | 'start';

export type GatewayMode = 'flow' | 'providers' | 'security' | 'routing' | 'cache-hit' | 'cache-miss';

export type GatewayView = {
  mode: GatewayMode;
  /** Provider receiving requests; `null` spreads them over all online providers. */
  target: ProviderId | null;
  offline: ProviderId[];
};

export type StoryControls = {
  provider: ProviderId;
  routeTarget: ProviderId | null;
  offline: ProviderId[];
  cacheOutcome: 'hit' | 'miss';
};

export function viewFor(section: SectionId, controls: StoryControls): GatewayView {
  const idle = { target: null, offline: [] };
  const views: Record<SectionId, GatewayView> = {
    hero: { mode: 'flow', ...idle },
    connectivity: { mode: 'providers', target: controls.provider, offline: [] },
    security: { mode: 'security', ...idle },
    routing: { mode: 'routing', target: controls.routeTarget, offline: controls.offline },
    caching: { mode: controls.cacheOutcome === 'hit' ? 'cache-hit' : 'cache-miss', ...idle },
    start: { mode: 'flow', ...idle },
  };
  return views[section];
}

export function describeView({ mode, target, offline }: GatewayView): string {
  const name = PROVIDERS.find((p) => p.id === target)?.label;
  const text: Record<GatewayMode, string> = {
    flow: 'Requests go from your application into the gateway, through the cache check and router, to a model provider. Some return early from cache.',
    providers: `Requests are being sent to ${name ?? 'your providers'}.`,
    security: 'A security boundary surrounds the gateway. Every request is checked inside it before reaching a provider.',
    routing: name ? `The router is sending requests to ${name}.` : 'No model can take the request under these limits.',
    'cache-hit': 'Cache hit: the stored response returns to your application without calling a provider.',
    'cache-miss': 'Cache miss: the request continues through the router to a model provider.',
  };
  return offline.length ? `${text[mode]} One provider is offline.` : text[mode];
}
