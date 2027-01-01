import { PROVIDERS, type ProviderId } from '../model/gateway';

/* One layout for both renderers, in scene units (y grows upward). */
export const APP = [0, 3.1] as const;
export const CACHE = [0, 1.3] as const;
export const ROUTER = [0, -0.4] as const;
export const PROVIDER_Y = -2.8;

export const PROVIDER_X: Record<ProviderId, number> = {
  openai_compatible: -2.4,
  gemini: -0.8,
  openrouter: 0.8,
  ollama: 2.4,
};

export const PROVIDER_NODES = PROVIDERS.map((p) => ({ ...p, x: PROVIDER_X[p.id] }));
