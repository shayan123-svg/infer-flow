import Link from 'next/link';
import { InferFlowLogo } from '../InferFlowLogo';
import styles from './marketing.module.css';

export function SiteHeader() {
  return (
    <header className={styles.header}>
      <Link href="/" className={styles.wordmark} aria-label="InferFlow home"><InferFlowLogo size={28} />InferFlow</Link>
      <nav aria-label="Main">
        <Link href="/#routing" className={styles.wide}>Routing</Link>
        <Link href="/#caching" className={styles.wide}>Caching</Link>
        <Link href="/docs">Docs</Link>
        <Link href="/overview">Live status</Link>
      </nav>
    </header>
  );
}
