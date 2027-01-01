import { LinkButton } from '@/components/ui/Button';
import styles from '../marketing.module.css';

export function FinalCta() {
  return (
    <>
      <h2 id="start-title" className={styles.heading}>Build smarter AI infrastructure.</h2>
      <p className={styles.lead}>Run InferFlow on your own machine and send a first request with the built-in test provider.</p>
      <div className={styles.actions}>
        <LinkButton href="/docs/quickstart">Get started</LinkButton>
        <LinkButton href="/docs" variant="secondary">Read the documentation</LinkButton>
      </div>
    </>
  );
}
