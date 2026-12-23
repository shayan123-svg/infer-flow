import type { ComponentType, ReactNode } from 'react';
import { InferFlowLogo } from '../InferFlowLogo';
import { integrationSnippet, metadataFields } from './content';

type LinkProps = { href: string; className?: string; children: ReactNode };

export function DashboardPreview({ LinkComponent }: { LinkComponent: ComponentType<LinkProps> }) {
  return (
    <div className="ifl-dash" role="region" aria-label="InferFlow dashboard preview">
      <div className="ifl-dash-chrome">
        <div className="ifl-dash-dots" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>
        <div className="ifl-dash-tab">InferFlow Console</div>
        <LinkComponent href="/overview" className="ifl-dash-live">
          <span className="ifl-dash-live-dot" aria-hidden="true" />
          Live Status
        </LinkComponent>
      </div>

      <div className="ifl-dash-body">
        <aside className="ifl-dash-nav" aria-label="Dashboard preview navigation">
          <div className="ifl-dash-brand">
            <InferFlowLogo size={16} variant="badge" />
            <span>InferFlow</span>
          </div>
          <ul>
            <li className="is-active">Overview</li>
            <li>Gateway</li>
            <li>Providers</li>
            <li>Routing</li>
            <li>Security</li>
            <li>Logs</li>
          </ul>
          <div className="ifl-dash-meta-note">Metadata only · BYOK</div>
        </aside>

        <div className="ifl-dash-grid">
          <div className="ifl-dash-panel ifl-dash-code-panel">
            <div className="ifl-dash-panel-head">
              <span>Quickstart · OpenAI SDK</span>
              <span className="ifl-dash-pill">BYOK</span>
            </div>
            <pre tabIndex={0} aria-label="Python integration example">
              <code>
                {integrationSnippet.map((line, index) => (
                  <span key={index} className={line.includes('base_url') ? 'ifl-dash-code-hl' : undefined}>
                    {line || ' '}
                    {'\n'}
                  </span>
                ))}
              </code>
            </pre>
          </div>

          <div className="ifl-dash-panel">
            <div className="ifl-dash-panel-head">
              <span>Latency &amp; Fallback</span>
              <span className="ifl-dash-stat">p95</span>
            </div>
            <svg viewBox="0 0 220 82" className="ifl-dash-chart" aria-hidden="true">
              <defs>
                <linearGradient id="ifl-line-fill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#14213D" stopOpacity="0.22" />
                  <stop offset="100%" stopColor="#14213D" stopOpacity="0.01" />
                </linearGradient>
              </defs>
              <path d="M4,66 C28,58 46,42 74,46 C102,50 120,24 148,28 C176,32 192,16 216,22 L216,78 L4,78 Z" fill="url(#ifl-line-fill)" />
              <path d="M4,66 C28,58 46,42 74,46 C102,50 120,24 148,28 C176,32 192,16 216,22" fill="none" stroke="#14213D" strokeWidth="2.2" strokeLinecap="round" />
              <circle cx="148" cy="28" r="3.4" fill="#FF6B5B" />
            </svg>
            <div className="ifl-dash-chips">
              {metadataFields.slice(0, 3).map((field) => (
                <span key={field}>{field}</span>
              ))}
            </div>
          </div>

          <div className="ifl-dash-panel">
            <div className="ifl-dash-panel-head">
              <span>Token &amp; Cost Telemetry</span>
              <span className="ifl-dash-stat is-coral">No prompt text</span>
            </div>
            <svg viewBox="0 0 260 88" className="ifl-dash-chart" aria-hidden="true">
              <defs>
                <linearGradient id="ifl-coral-area" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#FF6B5B" stopOpacity="0.52" />
                  <stop offset="100%" stopColor="#FF6B5B" stopOpacity="0.04" />
                </linearGradient>
              </defs>
              <path
                d="M4,74 L36,64 L68,68 L104,48 L138,54 L172,32 L206,40 L238,16 L256,22 L256,84 L4,84 Z"
                fill="url(#ifl-coral-area)"
              />
              <path
                d="M4,74 L36,64 L68,68 L104,48 L138,54 L172,32 L206,40 L238,16 L256,22"
                fill="none"
                stroke="#FF6B5B"
                strokeWidth="2.4"
                strokeLinejoin="round"
              />
            </svg>
          </div>

          <div className="ifl-dash-panel">
            <div className="ifl-dash-panel-head">
              <span>Routed Providers</span>
              <span className="ifl-dash-stat">auto</span>
            </div>
            <div className="ifl-dash-donut-row">
              <svg viewBox="0 0 80 80" className="ifl-dash-donut" aria-hidden="true">
                <circle cx="40" cy="40" r="28" fill="none" stroke="#E8E1D5" strokeWidth="10" />
                <circle cx="40" cy="40" r="28" fill="none" stroke="#14213D" strokeWidth="10" strokeDasharray="86 176" strokeDashoffset="0" transform="rotate(-90 40 40)" />
                <circle cx="40" cy="40" r="28" fill="none" stroke="#FF6B5B" strokeWidth="10" strokeDasharray="52 176" strokeDashoffset="-88" transform="rotate(-90 40 40)" />
                <circle cx="40" cy="40" r="28" fill="none" stroke="#6E829E" strokeWidth="10" strokeDasharray="34 176" strokeDashoffset="-142" transform="rotate(-90 40 40)" />
              </svg>
              <ul className="ifl-dash-legend">
                <li><i className="is-navy" />OpenAI</li>
                <li><i className="is-coral" />Gemini</li>
                <li><i className="is-slate" />Cache / Fallback</li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
