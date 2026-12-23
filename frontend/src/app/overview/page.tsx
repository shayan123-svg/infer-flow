import { HealthStatus } from '@/components/health-status';
import { InferFlowLogo } from '@/components/InferFlowLogo';
import Link from 'next/link';

const futureSections = [
  ['Models', 'Model registry and capability details'],
  ['Providers', 'Provider connections and configuration'],
  ['Routing', 'Policies and routing decisions'],
  ['Requests', 'Inference request inspection'],
  ['Benchmarks', 'Reproducible performance comparisons'],
];

export default function Home() {
  return (
    <div className="workspace">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <aside className="sidebar">
        <div className="sidebar-inner">
          <Link className="brand" href="/" aria-label="InferFlow product home">
            <InferFlowLogo size={28} variant="badge" className="brand-logo" />
            <span>InferFlow</span>
          </Link>
          <p className="nav-caption">Workspace</p>
          <nav aria-label="Primary navigation">
            <ul className="nav-list">
              <li><a className="nav-link active" href="#overview" aria-current="page"><span aria-hidden="true">◫</span>Overview</a></li>
              {futureSections.map(([title]) => <li key={title}><span className="nav-link disabled-link" aria-disabled="true"><span aria-hidden="true">◇</span>{title}<span className="soon-label">Soon</span></span></li>)}
            </ul>
          </nav>
          <div className="sidebar-foot"><span className="local-dot" />Local instance</div>
        </div>
      </aside>

      <main id="main-content" className="main-content" tabIndex={-1}>
        <header className="topbar">
          <span className="topbar-crumb">Workspace / Overview</span>
          <div className="overview-topbar-links">
            <span className="phase-tag">Phase 1 · foundation</span>
            <Link href="/" className="overview-home-link">
              Product page <span aria-hidden="true">↗</span>
            </Link>
          </div>
        </header>
        <div className="page-content" id="overview">
          <section className="intro">
            <p className="eyebrow">Control room</p>
            <h1>A clear view of your<br className="desktop-break" /> inference gateway.</h1>
            <p className="intro-copy">Start with the service itself. The rest of your workspace will appear as those systems come online.</p>
          </section>
          <HealthStatus />
          <section className="roadmap" aria-labelledby="workspace-heading">
            <div className="section-heading"><div><p className="eyebrow">Workspace map</p><h2 id="workspace-heading">What’s coming into view</h2></div><span className="planned-count">5 planned areas</span></div>
            <ul className="future-grid">
              {futureSections.map(([title, description], index) => <li key={title} id={title.toLowerCase()} className="future-item">
                <span className="future-index">0{index + 1}</span><div><h3>{title}</h3><p>{description}</p></div><span className="not-built">Not yet implemented</span>
              </li>)}
            </ul>
          </section>
          <footer className="page-footer"><span>InferFlow · Local first</span><span>Foundation view</span></footer>
        </div>
      </main>
    </div>
  );
}
