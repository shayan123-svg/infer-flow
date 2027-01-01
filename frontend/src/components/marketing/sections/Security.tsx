'use client';

import { useState } from 'react';
import styles from '../marketing.module.css';

const STEPS = [
  { title: 'Authenticate', detail: 'The InferFlow API key is checked against a stored hash. The key itself is not kept.' },
  { title: 'Limit', detail: 'Rate limits and monthly quotas apply to your organization and key.' },
  { title: 'Apply policy', detail: 'Routing policies can allow or deny providers, models and regions.' },
  { title: 'Use the credential', detail: 'Provider keys are stored with AES-256-GCM, decrypted only on the server and never returned by the API.' },
  { title: 'Record', detail: 'Each request is logged with an ID, status, model and usage. Prompts are not logged by default.' },
];

export function Security() {
  const [step, setStep] = useState(0);
  return (
    <>
      <h2 id="security-title" className={styles.heading}>Security built into the gateway.</h2>
      <p className={styles.lead}>Data is scoped to your organization. Follow one request through the checks.</p>
      <ol className={styles.steps}>
        {STEPS.map((item, index) => (
          <li key={item.title}>
            <button type="button" aria-expanded={step === index} onClick={() => setStep(index)}>{item.title}</button>
            {step === index && <p>{item.detail}</p>}
          </li>
        ))}
      </ol>
      <p className={styles.note}>Responses are stored only for caching and idempotent retries. InferFlow claims no compliance certification.</p>
    </>
  );
}
