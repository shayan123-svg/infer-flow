'use client';

import { useEffect, useState } from 'react';
import { prefersReducedMotion, supportsWebGL } from './capabilities';
import type { SectionId } from './model/gateway';

const WIDE = '(min-width: 900px)';
const REDUCED = '(prefers-reduced-motion: reduce)';

/** Decides between 3D and SVG, and tracks which story section is in view. */
export function useStoryStage() {
  const [immersive, setImmersive] = useState(false);
  const [section, setSection] = useState<SectionId>('hero');
  const [visible, setVisible] = useState(true);

  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return;
    const queries = [window.matchMedia(WIDE), window.matchMedia(REDUCED)];
    const decide = () => setImmersive(queries[0].matches && !prefersReducedMotion() && supportsWebGL());
    decide();
    queries.forEach((q) => q.addEventListener?.('change', decide));
    return () => queries.forEach((q) => q.removeEventListener?.('change', decide));
  }, []);

  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') return;
    const nodes = document.querySelectorAll<HTMLElement>('[data-story]');
    const onScreen = new Set<Element>();
    // The section crossing the middle of the viewport is the current one.
    const current = new IntersectionObserver(
      (entries) => entries.forEach((e) => e.isIntersecting && setSection((e.target as HTMLElement).dataset.story as SectionId)),
      { rootMargin: '-50% 0px -50% 0px' },
    );
    // Stop rendering when only full-width panels cover the screen.
    const any = new IntersectionObserver((entries) => {
      entries.forEach((e) => (e.isIntersecting ? onScreen.add(e.target) : onScreen.delete(e.target)));
      setVisible(onScreen.size > 0);
    });
    nodes.forEach((node) => { current.observe(node); any.observe(node); });
    return () => { current.disconnect(); any.disconnect(); };
  }, []);

  return { immersive, setImmersive, section, visible };
}
