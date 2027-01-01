import type { ReactNode } from 'react';
import { cx } from './cx';
import styles from './ui.module.css';

export function Card({ title, className, children }: { title?: string; className?: string; children: ReactNode }) {
  return (
    <section className={cx(styles.card, className)}>
      {title && <h3 className={styles.cardTitle}>{title}</h3>}
      {children}
    </section>
  );
}

type StatCardProps = {
  label: string;
  /** `null` means the API has no value, which is different from zero. */
  value: string | null;
  /** Unit and time window, for example "Last 24 hours". */
  context: string;
};

export function StatCard({ label, value, context }: StatCardProps) {
  return (
    <div className={styles.card}>
      <p className={styles.statLabel}>{label}</p>
      <p className={styles.statValue}>{value ?? 'No data'}</p>
      <p className={styles.statContext}>{context}</p>
    </div>
  );
}
