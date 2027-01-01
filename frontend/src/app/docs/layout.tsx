import Link from 'next/link';
import { SiteFooter } from '@/components/marketing/SiteFooter';
import { SiteHeader } from '@/components/marketing/SiteHeader';
import shell from '@/components/marketing/marketing.module.css';
import styles from './docs.module.css';

export default function DocsLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className={shell.page}>
      <a className="skip-link" href="#content">Skip to content</a>
      <SiteHeader />
      <div className={styles.frame}>
        <div className={styles.body}>
          <nav aria-label="Documentation" className={styles.nav}>
            <Link href="/docs">Introduction</Link>
            <Link href="/docs/quickstart">Quickstart</Link>
          </nav>
          <main id="content" tabIndex={-1} className={styles.article}>{children}</main>
        </div>
      </div>
      <SiteFooter />
    </div>
  );
}
