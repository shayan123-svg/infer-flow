'use client';

import { useState } from 'react';
import { DemoBadge } from '@/components/ui/Badge';
import { StatCard } from '@/components/ui/Card';
import { Choice } from './Choice';
import { DEMO_WINDOWS, type DemoWindow } from './demo';
import styles from '../marketing.module.css';

const number = new Intl.NumberFormat('en-US');

function Bar({ label, value, max }: { label: string; value: number; max: number }) {
  return (
    <div className={styles.bar}>
      <span>{label}</span>
      <span className={styles.barTrack}><span style={{ width: `${(value / max) * 100}%` }} /></span>
      <span>{number.format(value)}</span>
    </div>
  );
}

export function Intelligence() {
  const [window, setWindow] = useState<DemoWindow>('day');
  const data = DEMO_WINDOWS[window];
  return (
    <section id="intelligence" className={styles.panel} aria-labelledby="intelligence-title">
      <h2 id="intelligence-title" className={styles.heading}>Know where every token goes.</h2>
      <div className={styles.toolbar}>
        <Choice legend="Window" value={window} onChange={setWindow} options={[{ id: 'day', label: '24 hours' }, { id: 'week', label: '7 days' }]} />
        <DemoBadge />
      </div>
      <div className={styles.stats}>
        <StatCard label="Requests" value={number.format(data.requests)} context={data.label} />
        <StatCard label="Tokens" value={number.format(data.tokens)} context={data.label} />
        <StatCard label="Estimated cost" value={`$${data.cost.toFixed(2)}`} context="From prices you enter per model" />
        <StatCard label="Cache hit rate" value={`${((data.cacheHits / data.requests) * 100).toFixed(1)}%`} context="Exact and similarity hits" />
        <StatCard label="Average latency" value={`${data.gatewayMs} ms`} context="Measured at the gateway" />
        <StatCard label="Failed requests" value={number.format(data.failed)} context={data.label} />
      </div>
      <h3 className={styles.subheading}>Provider calls, before and after caching</h3>
      <Bar label="Without cache" value={data.requests} max={data.requests} />
      <Bar label="With cache" value={data.requests - data.cacheHits} max={data.requests} />
    </section>
  );
}
