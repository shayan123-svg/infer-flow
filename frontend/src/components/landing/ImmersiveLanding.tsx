'use client';

import { Canvas } from '@react-three/fiber';
import {
  Component,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  type ErrorInfo,
  type MutableRefObject,
  type ReactNode,
  type RefObject,
} from 'react';
import { NeutralToneMapping } from 'three';
import { prefersReducedMotion } from './capabilities';
import { chapters } from './content';
import { Scene, type StoryLayout } from './scene/Scene';

export type ImmersiveController = { jumpTo: (index: number) => void };

type ImmersiveProps = {
  storyRef: RefObject<HTMLElement | null>;
  controllerRef: MutableRefObject<ImmersiveController | null>;
  scrollProgressRef: MutableRefObject<number>;
  sceneReady: boolean;
  onReady: () => void;
  onActiveChange: (index: number) => void;
  onFailure: () => void;
};

class SceneErrorBoundary extends Component<{ onError: () => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.warn('InferFlow 3D scene unavailable, showing static story.', error.message, info.componentStack ? '' : '');
    this.props.onError();
  }

  render() {
    return this.state.failed ? null : this.props.children;
  }
}

export default function ImmersiveLanding({
  storyRef,
  controllerRef,
  scrollProgressRef,
  sceneReady,
  onReady,
  onActiveChange,
  onFailure,
}: ImmersiveProps) {
  const scrollTargetRef = useRef(0);
  const scrollOffsetRef = useRef(0);
  const pointerRef = useRef({ x: 0, y: 0 });
  const activeRef = useRef(0);
  const jumpLockUntilRef = useRef(0);
  const invalidateRef = useRef<(() => void) | null>(null);

  const layout = useRef<StoryLayout>({
    stops: [0, 0.25, 0.5, 0.75, 1],
    sectionTops: [0, 0, 0, 0, 0],
    height: 0,
    story: null,
  });

  const measure = useCallback(() => {
    const story = storyRef.current;
    layout.current.story = story;
    const viewport = window.innerHeight || 1;
    if (!story) return;
    const height = story.offsetHeight;
    const travel = Math.max(1, height - viewport);
    const tops = chapters.map((chapter) => story.querySelector<HTMLElement>(`#${chapter.id}`)?.offsetTop ?? 0);
    layout.current.height = height;
    layout.current.sectionTops = tops;
    layout.current.stops = tops.map((top) => Math.min(1, top / travel));
  }, [storyRef]);

  const syncFromWindow = useCallback(
    (snap = false) => {
      const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      const offset = Math.min(1, Math.max(0, window.scrollY / maxScroll));
      scrollTargetRef.current = offset;
      scrollProgressRef.current = offset;
      if (snap) scrollOffsetRef.current = offset;
      invalidateRef.current?.();

      if (performance.now() < jumpLockUntilRef.current) return;

      const marker = window.scrollY + window.innerHeight * 0.36;
      let next = 0;
      layout.current.sectionTops.forEach((top, index) => {
        if (top <= marker) next = index;
      });
      if (window.scrollY > 0 && offset >= 0.985) next = chapters.length - 1;
      if (next !== activeRef.current) {
        activeRef.current = next;
        onActiveChange(next);
      }
    },
    [onActiveChange, scrollProgressRef],
  );

  useLayoutEffect(() => {
    measure();
    syncFromWindow(true);
    const story = storyRef.current;
    const observer = new ResizeObserver(() => {
      measure();
      syncFromWindow(false);
    });
    if (story) observer.observe(story);
    observer.observe(document.documentElement);

    let cancelled = false;
    document.fonts?.ready?.then(() => {
      if (cancelled) return;
      measure();
      syncFromWindow(false);
    });

    return () => {
      cancelled = true;
      observer.disconnect();
    };
  }, [measure, storyRef, syncFromWindow]);

  useEffect(() => {
    let animFrame = 0;
    const cancelScrollAnim = () => {
      if (animFrame) {
        window.cancelAnimationFrame(animFrame);
        animFrame = 0;
      }
    };

    controllerRef.current = {
      jumpTo(index) {
        cancelScrollAnim();
        measure();
        const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
        const targetTop = Math.min(layout.current.sectionTops[index] ?? 0, maxScroll);
        const startY = window.scrollY;
        const delta = targetTop - startY;
        const smooth = !prefersReducedMotion() && Math.abs(delta) > 2;
        activeRef.current = index;
        onActiveChange(index);

        if (!smooth) {
          jumpLockUntilRef.current = 0;
          window.scrollTo({ top: targetTop, behavior: 'instant' });
          syncFromWindow(true);
          return;
        }

        const duration = 500;
        const startTime = performance.now();
        jumpLockUntilRef.current = startTime + duration + 80;

        const step = (now: number) => {
          const p = Math.min(1, (now - startTime) / duration);
          const eased = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
          window.scrollTo({ top: startY + delta * eased, behavior: 'instant' });
          syncFromWindow(false);
          if (p < 1) {
            animFrame = window.requestAnimationFrame(step);
          } else {
            animFrame = 0;
            jumpLockUntilRef.current = 0;
            syncFromWindow(false);
          }
        };
        animFrame = window.requestAnimationFrame(step);
      },
    };

    const onScroll = () => syncFromWindow(false);
    const onUserInterrupt = () => {
      cancelScrollAnim();
      jumpLockUntilRef.current = 0;
    };
    const onResize = () => {
      measure();
      syncFromWindow(false);
    };
    const onPointerMove = (event: PointerEvent) => {
      const w = window.innerWidth || 1;
      const h = window.innerHeight || 1;
      pointerRef.current.x = (event.clientX / w) * 2 - 1;
      pointerRef.current.y = -((event.clientY / h) * 2 - 1);
    };

    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('wheel', onUserInterrupt, { passive: true });
    window.addEventListener('touchstart', onUserInterrupt, { passive: true });
    window.addEventListener('resize', onResize, { passive: true });
    window.addEventListener('pointermove', onPointerMove, { passive: true });

    return () => {
      cancelScrollAnim();
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('wheel', onUserInterrupt);
      window.removeEventListener('touchstart', onUserInterrupt);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('pointermove', onPointerMove);
      controllerRef.current = null;
    };
  }, [controllerRef, measure, onActiveChange, syncFromWindow]);

  return (
    <div className={`ifl-stage ${sceneReady ? 'is-ready' : ''}`} aria-hidden="true">
      <SceneErrorBoundary onError={onFailure}>
        <Canvas
          className="ifl-canvas"
          dpr={[1, 1.5]}
          gl={{
            antialias: true,
            alpha: true,
            powerPreference: 'high-performance',
            toneMapping: NeutralToneMapping,
            toneMappingExposure: 1.06,
          }}
          camera={{ position: [0, 0.2, 9.8], fov: 36, near: 0.1, far: 140 }}
          onCreated={({ gl, invalidate }) => {
            invalidateRef.current = invalidate;
            gl.setClearColor(0x000000, 0);
            gl.domElement.setAttribute('aria-hidden', 'true');
            gl.domElement.addEventListener('webglcontextlost', (event) => {
              event.preventDefault();
              onFailure();
            });
          }}
        >
          <Scene
            layout={layout}
            scrollTargetRef={scrollTargetRef}
            scrollOffsetRef={scrollOffsetRef}
            pointerRef={pointerRef}
            onFirstFrame={onReady}
          />
        </Canvas>
      </SceneErrorBoundary>
    </div>
  );
}
