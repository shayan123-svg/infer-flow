'use client';

import { useState } from 'react';
import { Choice } from './Choice';
import styles from '../marketing.module.css';

type Kind = 'exact' | 'similarity';
type Outcome = 'hit' | 'miss';

const KINDS: Record<Kind, { how: string; hit: string; miss: string }> = {
  exact: {
    how: 'Matches only an identical request: same organization, model, messages and settings. Entries last 5 minutes by default.',
    hit: 'The same request again: the stored response is returned.',
    miss: 'One character differs, so the request goes to the model.',
  },
  similarity: {
    how: 'Called semantic caching in the settings. It compares character patterns, so it matches similar wording, not meaning. It needs opt-in on the organization, the policy and the request.',
    hit: 'Nearly identical wording clears the similarity threshold (0.95 by default).',
    miss: 'Same meaning in different words falls below the threshold.',
  },
};

export function Caching({ outcome, onOutcome }: { outcome: Outcome; onOutcome: (next: Outcome) => void }) {
  const [kind, setKind] = useState<Kind>('exact');
  const [repeat, setRepeat] = useState(20);
  const entry = KINDS[kind];
  return (
    <>
      <h2 id="caching-title" className={styles.heading}>Why pay twice for the same answer?</h2>
      <Choice legend="Cache type" value={kind} onChange={setKind} options={[{ id: 'exact', label: 'Exact' }, { id: 'similarity', label: 'Similarity' }]} />
      <p className={styles.body}>{entry.how}</p>
      <Choice legend="Next request" value={outcome} onChange={onOutcome} options={[{ id: 'hit', label: 'Cache hit' }, { id: 'miss', label: 'Cache miss' }]} />
      <p className={styles.result} aria-live="polite">{entry[outcome]}</p>
      <label className={styles.range}>
        <span>If {repeat}% of requests can be served from cache</span>
        <input type="range" min={0} max={60} step={5} value={repeat} onChange={(e) => setRepeat(Number(e.target.value))} />
      </label>
      <p className={styles.body}>{(1000 * (100 - repeat)) / 100} provider calls per 1,000 requests instead of 1,000. This is arithmetic, not a forecast.</p>
      <p className={styles.note}>Caching is off until you enable it. Streaming, tool use, and requests marked sensitive, personal or time-sensitive are never cached.</p>
    </>
  );
}
