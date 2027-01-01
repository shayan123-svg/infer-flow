'use client';

import { useState } from 'react';
import { Button } from './Button';
import styles from './ui.module.css';

type CopyState = 'idle' | 'copied' | 'failed';

const COPY_LABELS: Record<CopyState, string> = { idle: 'Copy', copied: 'Copied', failed: 'Copy failed' };

export function CodeBlock({ code, label }: { code: string; label: string }) {
  const [copyState, setCopyState] = useState<CopyState>('idle');

  async function copy() {
    try {
      // Unavailable on plain HTTP origins other than localhost, so failure is expected there.
      await navigator.clipboard.writeText(code);
      setCopyState('copied');
    } catch {
      setCopyState('failed');
    }
  }

  return (
    <figure className={styles.code} style={{ margin: 0 }}>
      <figcaption className={styles.codeHead}>
        <span>{label}</span>
        <Button variant="ghost" onClick={() => void copy()} aria-live="polite">{COPY_LABELS[copyState]}</Button>
      </figcaption>
      <pre tabIndex={0}><code>{code}</code></pre>
    </figure>
  );
}
