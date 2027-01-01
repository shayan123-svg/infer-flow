import { Switch } from '@/components/ui/Switch';
import { PROVIDERS, type ProviderId } from '../model/gateway';
import type { RoutingResult, Strategy } from '../model/routing';
import { Choice } from './Choice';
import styles from '../marketing.module.css';

const STRATEGIES: ReadonlyArray<{ id: Strategy; label: string }> = [
  { id: 'balanced', label: 'Balanced' },
  { id: 'cheapest', label: 'Cheapest' },
  { id: 'fastest', label: 'Fastest' },
  { id: 'quality_first', label: 'Quality first' },
];

export type RoutingSettings = { strategy: Strategy; maxLatencyMs: number; offline: ProviderId[] };

type Props = {
  settings: RoutingSettings;
  result: RoutingResult;
  onChange: (next: RoutingSettings) => void;
};

export function Routing({ settings, result, onChange }: Props) {
  const winner = result.ranked[0];
  const outage = settings.offline.includes('openai_compatible');
  return (
    <>
      <h2 id="routing-title" className={styles.heading}>Not just connected. Intelligently routed.</h2>
      <p className={styles.lead}>Hard limits remove models first: capabilities, availability, cost and latency. The rest are scored by your strategy.</p>
      <Choice legend="Strategy" value={settings.strategy} options={STRATEGIES} onChange={(strategy) => onChange({ ...settings, strategy })} />
      <label className={styles.range}>
        <span>Latency limit: {settings.maxLatencyMs} ms</span>
        <input type="range" min={400} max={2000} step={100} value={settings.maxLatencyMs} onChange={(e) => onChange({ ...settings, maxLatencyMs: Number(e.target.value) })} />
      </label>
      <Switch label="Simulate an outage at the OpenAI-compatible provider" checked={outage} onCheckedChange={(on) => onChange({ ...settings, offline: on ? ['openai_compatible'] : [] })} />
      <div className={styles.result} aria-live="polite">
        <p>
          {winner
            ? <>Selected: <strong>{winner.name}</strong> on {PROVIDERS.find((p) => p.id === winner.provider)?.label}</>
            : <strong>No eligible model. The gateway returns an error instead of breaking a limit.</strong>}
        </p>
        <ul>{result.rejected.map((r) => <li key={r.name}>{r.name}: {r.reason}</li>)}</ul>
      </div>
      <p className={styles.note}>Illustration with made-up models. It follows the router&apos;s rules, not real model results.</p>
    </>
  );
}
