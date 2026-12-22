'use client';

import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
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
  const [active, setActive] = useState(0);
  const controller = useRef<ImmersiveController | null>(null);
  const scrollProgressRef = useRef(0);
  const staticStory = useRef<HTMLElement>(null);

  useEffect(() => {
    const media = typeof window.matchMedia === 'function' ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
    const decide = () => setMode(!prefersReducedMotion() && supportsWebGL() ? 'immersive' : 'static');
    decide();
    media?.addEventListener?.('change', decide);
    return () => media?.removeEventListener?.('change', decide);
  }, []);

  useEffect(() => {
    if (mode !== 'static') return;
    const update = () => {
      const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      scrollProgressRef.current = Math.min(1, Math.max(0, window.scrollY / maxScroll));
      const marker = window.innerHeight * 0.4;
      let current = 0;
      chapters.forEach((chapter, index) => {
        const top = document.getElementById(chapter.id)?.getBoundingClientRect().top ?? Infinity;
        if (top <= marker) current = index;
      });
      setActive(current);
    };
    update();
    window.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
    return () => {
      window.removeEventListener('scroll', update);
      window.removeEventListener('resize', update);
    };
  }, [mode]);

  const jump = useCallback(
    (index: number) => {
      if (mode === 'immersive' && controller.current) {
        controller.current.jumpTo(index);
      } else {
        const smooth = !prefersReducedMotion();
        document.getElementById(chapters[index].id)?.scrollIntoView({ behavior: smooth ? 'smooth' : 'auto', block: 'start' });
      }
      focusHeading(index);
      setActive(index);
    },
    [mode],
  );

  const fallBack = useCallback(() => setMode('static'), []);

  return (
    <div className={`ifl-root ifl-mode-${mode}`} data-active-chapter={chapters[active].id}>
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

      <header className="ifl-header">
        <Link href="/" className="ifl-wordmark" aria-label="InferFlow home">
          <span className="ifl-wordmark-mark" aria-hidden="true" />
          InferFlow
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
          controllerRef={controller}
          scrollProgressRef={scrollProgressRef}
          onActiveChange={setActive}
          onJump={jump}
          onFailure={fallBack}
        />
      ) : (
        <Story ref={staticStory} variant="static" onJump={jump} />
      )}
    </div>
  );
}
