import { LinkButton } from '@/components/ui/Button';
import styles from '../marketing.module.css';

export function Hero() {
  return (
    <>
      <h1 id="hero-title" className={styles.display}>Your AI infrastructure. <span>Intelligently optimized.</span></h1>
      <p className={styles.lead}>One intelligent gateway to connect, monitor and optimize every LLM request across your AI applications.</p>
      <div className={styles.actions}>
        <LinkButton href="#problem">Explore InferFlow</LinkButton>
        <LinkButton href="/docs" variant="secondary">View documentation</LinkButton>
      </div>
      <p className={styles.note}>Self-hosted. Bring your own provider keys.</p>
    </>
  );
}
