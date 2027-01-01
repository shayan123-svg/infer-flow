import { PROVIDERS, type ProviderId } from '../model/gateway';
import { Choice } from './Choice';
import styles from '../marketing.module.css';

export function Connectivity({ provider, onSelect }: { provider: ProviderId; onSelect: (id: ProviderId) => void }) {
  const selected = PROVIDERS.find((p) => p.id === provider) ?? PROVIDERS[0];
  return (
    <>
      <h2 id="connectivity-title" className={styles.heading}>Every provider. One integration.</h2>
      <p className={styles.lead}>Your application calls one OpenAI-style chat endpoint. You register providers, their models and your own keys in InferFlow.</p>
      <Choice legend="Provider type" value={provider} onChange={onSelect} options={PROVIDERS} />
      <p className={styles.body} aria-live="polite">{selected.detail}</p>
      <p className={styles.note}>Repeated failures put a model into a short cooldown, and routing skips it until it recovers.</p>
    </>
  );
}
