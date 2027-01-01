'use client';

import dynamic from 'next/dynamic';
import { Component, useState, type ReactNode } from 'react';
import { viewFor, type ProviderId, type StoryControls } from './model/gateway';
import { simulateRouting } from './model/routing';
import { Caching } from './sections/Caching';
import { Connectivity } from './sections/Connectivity';
import { ConsolePreview } from './sections/ConsolePreview';
import { FinalCta } from './sections/FinalCta';
import { Hero } from './sections/Hero';
import { Intelligence } from './sections/Intelligence';
import { Problem } from './sections/Problem';
import { Routing, type RoutingSettings } from './sections/Routing';
import { Security } from './sections/Security';
import { StorySection } from './sections/StorySection';
import { SiteFooter } from './SiteFooter';
import { SiteHeader } from './SiteHeader';
import { useStoryStage } from './useStoryStage';
import styles from './marketing.module.css';

const GatewayCanvas = dynamic(() => import('./visual/GatewayCanvas'), { ssr: false });

/** If WebGL or the 3D chunk fails, fall back to the SVG diagrams. */
class SceneBoundary extends Component<{ onError: () => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() { this.props.onError(); }
  render() { return this.state.failed ? null : this.props.children; }
}

export function LandingPage() {
  const { immersive, setImmersive, section, visible } = useStoryStage();
  const [provider, setProvider] = useState<ProviderId>('openai_compatible');
  const [routing, setRouting] = useState<RoutingSettings>({ strategy: 'balanced', maxLatencyMs: 2000, offline: [] });
  const [cacheOutcome, setCacheOutcome] = useState<'hit' | 'miss'>('hit');

  const result = simulateRouting(routing);
  const controls: StoryControls = { provider, routeTarget: result.ranked[0]?.provider ?? null, offline: routing.offline, cacheOutcome };
  const stage = { immersive };
  const fallBack = () => setImmersive(false);

  return (
    <div className={styles.page}>
      <a className="skip-link" href="#content">Skip to content</a>
      <SiteHeader />
      {immersive && (
        <SceneBoundary onError={fallBack}>
          <GatewayCanvas view={viewFor(section, controls)} running={visible} onFailure={fallBack} />
        </SceneBoundary>
      )}
      <main id="content" tabIndex={-1}>
        <StorySection id="hero" view={viewFor('hero', controls)} {...stage}><Hero /></StorySection>
        <Problem />
        <StorySection id="connectivity" view={viewFor('connectivity', controls)} {...stage}><Connectivity provider={provider} onSelect={setProvider} /></StorySection>
        <StorySection id="security" view={viewFor('security', controls)} {...stage}><Security /></StorySection>
        <StorySection id="routing" view={viewFor('routing', controls)} {...stage}><Routing settings={routing} result={result} onChange={setRouting} /></StorySection>
        <StorySection id="caching" view={viewFor('caching', controls)} {...stage}><Caching outcome={cacheOutcome} onOutcome={setCacheOutcome} /></StorySection>
        <Intelligence />
        <ConsolePreview />
        <StorySection id="start" view={viewFor('start', controls)} {...stage}><FinalCta /></StorySection>
      </main>
      <SiteFooter />
    </div>
  );
}
