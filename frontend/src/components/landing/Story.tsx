import Link from 'next/link';
import { forwardRef, type ComponentType, type ReactNode } from 'react';
import { deploymentChoices, routingFactors, securityHighlights } from './content';
import { DashboardPreview } from './DashboardPreview';
import { SmokeMistOverlay } from './SmokeMistOverlay';

export type StoryVariant = 'static' | 'immersive';

type LinkProps = { href: string; className?: string; children: ReactNode };

/** Plain anchor for the 3D HTML layer, which renders in a separate React root. */
export function PlainLink({ href, className, children }: LinkProps) {
  return (
    <a href={href} className={className}>
      {children}
    </a>
  );
}

type StoryProps = {
  variant: StoryVariant;
  onJump: (index: number) => void;
  LinkComponent?: ComponentType<LinkProps>;
};

export const Story = forwardRef<HTMLElement, StoryProps>(function Story({ variant, onJump, LinkComponent = Link }, ref) {
  return (
    <main ref={ref} id="story" className={`ifl-story ifl-story-${variant}`} tabIndex={-1}>
      {/* Section 01 — Hero */}
      <section id="hero" className="ifl-sec ifl-sec-hero" aria-labelledby="hero-title">
        <div className="ifl-rule-head">
          <span className="ifl-rule" aria-hidden="true" />
          <p className="ifl-sec-label">Section 01 — Hero</p>
        </div>
        <div className="ifl-hero-grid">
          <div className="ifl-hero-copy">
            <h1 id="hero-title" className="ifl-serif ifl-hero-title" tabIndex={-1}>
              One endpoint.{' '}
              <span className="ifl-hero-title-muted">Every LLM provider.</span>
            </h1>
            <p className="ifl-lead">One intelligent gateway for your AI infrastructure.</p>
            <div className="ifl-actions">
              <LinkComponent href="/overview" className="ifl-cta">
                Live gateway status
              </LinkComponent>
              <button type="button" className="ifl-ghost" onClick={() => onJump(1)}>
                Explore the pipeline
              </button>
            </div>
          </div>
          {variant === 'static' ? (
            <figure className="ifl-static-poster">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src="/images/inferflow-hero-poster.jpg"
                alt="InferFlow gateway visual showing a request routed cleanly through a faceted navy-to-cream glass prism."
                width={2720}
                height={1530}
              />
            </figure>
          ) : null}
        </div>
      </section>

      {/* Section 02 — Provider Connection */}
      <section id="providers" className="ifl-sec ifl-sec-providers" aria-labelledby="providers-title">
        <div className="ifl-rule-head">
          <span className="ifl-rule" aria-hidden="true" />
          <p className="ifl-sec-label">Section 02 —</p>
          <h2 id="providers-title" className="ifl-serif ifl-sec-heading" tabIndex={-1}>
            Provider Connection
          </h2>
        </div>
        <div className="ifl-providers-layout">
          <div className="ifl-stage-spacer" aria-hidden="true" />
          <div className="ifl-side-copy ifl-side-right">
            <h3 className="ifl-serif ifl-sub-display">
              Bring every{' '}
              <br />
              provider{' '}
              <br />
              together.
            </h3>
            <p className="ifl-body">
              Connect multiple AI models through one unified API. Keep your own OpenAI, Gemini, and custom provider accounts (BYOK).
            </p>
          </div>
        </div>
      </section>

      {/* Section 03 — Security at Every Request */}
      <section id="security" className="ifl-sec ifl-sec-security" aria-labelledby="security-title">
        <div className="ifl-security-layout">
          <div className="ifl-side-copy ifl-side-left">
            <p className="ifl-sec-label">Section 03 — Security</p>
            <h2 id="security-title" className="ifl-serif ifl-sub-display" tabIndex={-1}>
              Security at{' '}
              <br />
              every request.
            </h2>
            <p className="ifl-body">Protect provider credentials, authenticate requests and enforce access policies.</p>
            <ul className="ifl-tag-list" aria-label="Security safeguards">
              {securityHighlights.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
            <p className="ifl-micro-note">
              Provider keys are encrypted with AES-256-GCM and never returned to the browser after submission.
            </p>
          </div>
          <div className="ifl-stage-spacer" aria-hidden="true" />
        </div>
      </section>

      {/* Section 04 — Intelligent Routing */}
      <section id="routing" className="ifl-sec ifl-sec-routing" aria-labelledby="routing-title">
        <div className="ifl-rule-head">
          <span className="ifl-rule is-dark" aria-hidden="true" />
          <p className="ifl-sec-label is-dark">Section 04 —</p>
          <h2 id="routing-title" className="ifl-serif ifl-sec-heading is-dark" tabIndex={-1}>
            Intelligent Routing
          </h2>
        </div>
        <div className="ifl-routing-layout">
          <div className="ifl-stage-spacer" aria-hidden="true" />
          <div className="ifl-side-copy ifl-side-right is-dark">
            <h3 className="ifl-serif ifl-sub-display is-dark">
              Not just connected.{' '}
              <br />
              Intelligently routed.
            </h3>
            <p className="ifl-body is-dark">Choose models based on cost, latency, capabilities and availability.</p>
            <ul className="ifl-tag-list is-dark" aria-label="Routing policy signals">
              {routingFactors.map((factor) => (
                <li key={factor}>{factor}</li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* Section 05 — One API. Your Entire Application. */}
      <section id="one-api" className="ifl-sec ifl-sec-one-api" aria-labelledby="one-api-title">
        <header className="ifl-one-api-head">
          <h2 id="one-api-title" className="ifl-serif ifl-one-api-title" tabIndex={-1}>
            One API.{' '}
            <span>Your entire application.</span>
          </h2>
          <p className="ifl-one-api-sub">Integrate once. Manage your AI infrastructure from one place.</p>
        </header>

        <div className="ifl-chip-clearance" aria-hidden="true" />

        <div className="ifl-dash-row">
          <div className="ifl-dash-mist-spacer" aria-hidden="true" />

          <DashboardPreview LinkComponent={LinkComponent} />

          <div className="ifl-dash-aside">
            <h3 className="ifl-serif ifl-aside-title">
              Cloud or Self-Hosted.{' '}
              <br />
              Bring Your Own Key.
            </h3>
            <p className="ifl-aside-body">
              Keep your own provider accounts and pay providers directly. InferFlow never owns or resells provider billing credits and makes no unproven cost or security guarantees.
            </p>
            <ul className="ifl-deploy-mini" aria-label="Deployment choices">
              {deploymentChoices.map((choice) => (
                <li key={choice.name}>
                  <strong>{choice.name}:</strong> {choice.detail}
                </li>
              ))}
            </ul>
            <LinkComponent href="/overview" className="ifl-pill-btn">
              View Live Status
            </LinkComponent>
          </div>
        </div>

        <SmokeMistOverlay scope="section" />

        <footer className="ifl-footer">
          <span>InferFlow · Managed LLM Gateway</span>
          <nav aria-label="Footer">
            <LinkComponent href="/overview">Live status</LinkComponent>
            <a
              href="#hero"
              onClick={(event) => {
                event.preventDefault();
                onJump(0);
              }}
            >
              Back to top
            </a>
          </nav>
        </footer>
      </section>
    </main>
  );
});
