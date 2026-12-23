'use client';

import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import { InferFlowLogo } from '../InferFlowLogo';
import { prefersReducedMotion, supportsWebGL } from './capabilities';
import { chapters } from './content';
import { Story } from './Story';
import type { ImmersiveController } from './ImmersiveLanding';
import './landing.css';

const ImmersiveLanding = dynamic(() => import('./ImmersiveLanding'), { ssr: false });

type Mode = 'static' | 'immersive';

function focusHeading(index: number) {
  document.getElementById(`${chapters[index].id}-title`)?.focus({ preventScroll: true });
}

export function LandingPage() {
  const [mode, setMode] = useState<Mode>('static');
  const [sceneReady, setSceneReady] = useState(false);
  const [active, setActive] = useState(0);
  const controller = useRef<ImmersiveController | null>(null);
  const scrollProgressRef = useRef(0);
  const storyRef = useRef<HTMLElement>(null);

  useEffect(() => {
    const media =
      typeof window.matchMedia === 'function'
        ? window.matchMedia('(prefers-reduced-motion: reduce)')
        : null;
    const decide = () => {
      const next: Mode = !prefersReducedMotion() && supportsWebGL() ? 'immersive' : 'static';
      setMode(next);
      if (next === 'static') setSceneReady(false);
    };
    decide();
    media?.addEventListener?.('change', decide);
    return () => media?.removeEventListener?.('change', decide);
  }, []);

  useEffect(() => {
    if (mode !== 'static') return;
    let rafId = 0;
    const update = () => {
      rafId = 0;
      const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      scrollProgressRef.current = Math.min(1, Math.max(0, window.scrollY / maxScroll));
      const marker = window.innerHeight * 0.4;
      let current = 0;
      chapters.forEach((chapter, index) => {
        const el = document.getElementById(chapter.id);
        if (!el) return;
        const rect = el.getBoundingClientRect();
        if (rect.height > 0 && rect.top <= marker) current = index;
      });
      setActive((prev) => (prev === current ? prev : current));
    };
    const onScroll = () => {
      if (rafId) return;
      rafId = window.requestAnimationFrame(update);
    };
    update();
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll, { passive: true });
    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
    };
  }, [mode]);

  const jump = useCallback(
    (index: number) => {
      if (mode === 'immersive' && controller.current) {
        controller.current.jumpTo(index);
      } else {
        const smooth = !prefersReducedMotion();
        document
          .getElementById(chapters[index].id)
          ?.scrollIntoView({ behavior: smooth ? 'smooth' : 'auto', block: 'start' });
      }
      focusHeading(index);
      setActive(index);
    },
    [mode],
  );

  const fallBack = useCallback(() => {
    setSceneReady(false);
    setMode('static');
  }, []);

  const handleSceneReady = useCallback(() => {
    setSceneReady(true);
  }, []);

  const headerSurface = active >= 3 ? 'light' : 'dark';

  return (
    <div
      className={`ifl-root ifl-mode-${mode} ${sceneReady ? 'ifl-scene-ready' : 'ifl-scene-loading'}`}
      data-active-chapter={chapters[active].id}
    >
      <a
        className="ifl-skip"
        href="#story"
        onClick={(event) => {
          event.preventDefault();
          jump(0);
        }}
      >
        Skip to story
      </a>

      <header className="ifl-header" data-surface={headerSurface}>
        <Link href="/" className="ifl-wordmark" aria-label="InferFlow home">
          <InferFlowLogo size={28} variant="badge" className="ifl-wordmark-svg" />
          <span>InferFlow</span>
        </Link>
        <nav className="ifl-chapters" aria-label="Story chapters">
          <ol>
            {chapters.map((chapter, index) => (
              <li key={chapter.id}>
                <button
                  type="button"
                  className="ifl-dot"
                  aria-current={active === index ? 'step' : undefined}
                  aria-label={`Section ${chapter.number}: ${chapter.label}`}
                  onClick={() => jump(index)}
                >
                  <span className="ifl-dot-mark" aria-hidden="true" />
                  <span className="ifl-dot-number" aria-hidden="true">{chapter.number}</span>
                  <span className="ifl-dot-label" aria-hidden="true">{chapter.label}</span>
                </button>
              </li>
            ))}
          </ol>
        </nav>
        <Link href="/overview" className="ifl-status-link">
          <span className="ifl-status-dot" aria-hidden="true" />
          Live Status
        </Link>
      </header>

      {mode === 'immersive' ? (
        <ImmersiveLanding
          storyRef={storyRef}
          controllerRef={controller}
          scrollProgressRef={scrollProgressRef}
          sceneReady={sceneReady}
          onReady={handleSceneReady}
          onActiveChange={setActive}
          onFailure={fallBack}
        />
      ) : null}

      <Story
        ref={storyRef}
        variant={mode === 'immersive' && sceneReady ? 'immersive' : 'static'}
        onJump={jump}
      />
    </div>
  );
}
