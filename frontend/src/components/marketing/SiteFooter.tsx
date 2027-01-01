import Link from 'next/link';
import styles from './marketing.module.css';

export function SiteFooter() {
  return (
    <footer className={styles.footer}>
      <span>InferFlow · Self-hosted LLM gateway</span>
      <nav aria-label="Footer">
        <Link href="/docs/quickstart">Quickstart</Link>
        <Link href="/docs">Documentation</Link>
        <Link href="/overview">Live status</Link>
        <a href="https://github.com/shayan123-svg/infer-flow">GitHub</a>
      </nav>
    </footer>
  );
}
