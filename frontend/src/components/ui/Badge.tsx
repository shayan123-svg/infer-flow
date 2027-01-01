import type { ReactNode } from 'react';
import { cx } from './cx';
import styles from './ui.module.css';

export type BadgeTone = 'neutral' | 'success' | 'warning' | 'critical';

export function Badge({ tone = 'neutral', children }: { tone?: BadgeTone; children: ReactNode }) {
  return <span className={cx(styles.badge, styles[tone])}>{children}</span>;
}

/** Required next to any sample figure shown on marketing pages. */
export function DemoBadge() {
  return <Badge tone="warning">Illustrative demo data</Badge>;
}
