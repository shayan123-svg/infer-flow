import type { ReactNode } from 'react';
import { cx } from './cx';
import styles from './ui.module.css';

export function EmptyState({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return (
    <div className={styles.state}>
      <strong>{title}</strong>
      <p>{description}</p>
      {action}
    </div>
  );
}

export function ErrorState({ message, requestId, action }: { message: string; requestId?: string; action?: ReactNode }) {
  return (
    <div className={cx(styles.state, styles.stateError)} role="alert">
      <strong>Something went wrong</strong>
      <p>{message}</p>
      {requestId && <p>Request ID: <code>{requestId}</code></p>}
      {action}
    </div>
  );
}

export function Skeleton({ label = 'Loading' }: { label?: string }) {
  return (
    <span role="status" aria-label={label}>
      <span className={styles.skeleton} aria-hidden="true" />
    </span>
  );
}
