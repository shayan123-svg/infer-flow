'use client';

import { useState } from 'react';
import { Choice } from './Choice';
import styles from '../marketing.module.css';

type Layout = 'direct' | 'gateway';

const PAINS = [
  'A separate integration for each provider',
  'Usage scattered across provider consoles',
  'Bills you only understand after they arrive',
  'Every task sent to the same model',
  'Identical requests paid for twice',
  'No view of cost per application',
];

const APPS = [40, 110, 180];
const MODELS = [25, 80, 135, 190];

function Wiring({ layout }: { layout: Layout }) {
  const label = layout === 'direct'
    ? 'Without a gateway, three applications each connect to four providers: twelve integrations.'
    : 'With a gateway, three applications and four providers each connect once: seven connections.';
  return (
    <svg viewBox="0 0 420 220" className={styles.wiring} role="img" aria-label={label}>
      {layout === 'direct'
        ? APPS.flatMap((a) => MODELS.map((m) => <path key={`${a}-${m}`} d={`M60 ${a} C 200 ${a}, 220 ${m}, 360 ${m}`} />))
        : [
            ...APPS.map((a) => <path key={`a${a}`} d={`M60 ${a} C 130 ${a}, 130 110, 190 110`} />),
            ...MODELS.map((m) => <path key={`m${m}`} d={`M230 110 C 290 110, 290 ${m}, 360 ${m}`} />),
            <rect key="hub" x="190" y="85" width="40" height="50" rx="8" />,
          ]}
      {APPS.map((a) => <circle key={a} cx="50" cy={a} r="11" />)}
      {MODELS.map((m) => <circle key={m} cx="370" cy={m} r="11" />)}
    </svg>
  );
}

export function Problem() {
  const [layout, setLayout] = useState<Layout>('direct');
  return (
    <section id="problem" className={styles.panel} aria-labelledby="problem-title">
      <h2 id="problem-title" className={styles.heading}>AI is powerful. Running it efficiently is complicated.</h2>
      <div className={styles.columns}>
        <ul className={styles.ruled}>{PAINS.map((pain) => <li key={pain}>{pain}</li>)}</ul>
        <div>
          <Choice legend="Compare" value={layout} onChange={setLayout} options={[{ id: 'direct', label: 'Direct to providers' }, { id: 'gateway', label: 'Through InferFlow' }]} />
          <Wiring layout={layout} />
          <p className={styles.caption}>{layout === 'direct' ? '3 apps × 4 providers = 12 integrations' : '3 apps + 4 providers = 7 connections'}</p>
        </div>
      </div>
    </section>
  );
}
