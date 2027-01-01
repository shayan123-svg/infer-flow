import { CodeBlock } from './CodeBlock';
import styles from './ui.module.css';

/** For values the API returns once, such as a newly created key. Never persist `secret`. */
export function SecretReveal({ label, secret }: { label: string; secret: string }) {
  return (
    <div className={styles.field}>
      <CodeBlock label={label} code={secret} />
      <p className={styles.hint}>Copy it now. It cannot be shown again.</p>
    </div>
  );
}
