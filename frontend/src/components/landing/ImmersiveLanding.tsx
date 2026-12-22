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
} from 'react';
import { chapters } from './content';
import { Scene, type StoryLayout } from './scene/Scene';
import { Story } from './Story';

export type ImmersiveController = { jumpTo: (index: number) => void };

type ImmersiveProps = {
  controllerRef: MutableRefObject<ImmersiveController | null>;
  scrollProgressRef: MutableRefObject<number>;
  onActiveChange: (index: number) => void;
  onJump: (index: number) => void;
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
  controllerRef,
  scrollProgressRef,
  onActiveChange,
  onJump,
  onFailure,
}: ImmersiveProps) {
  const scrollTargetRef = useRef(0);
  const scrollOffsetRef = useRef(0);
  const pointerRef = useRef({ x: 0, y: 0 });
  const activeRef = useRef(0);
  const invalidateRef = useRef<(() => void) | null>(null);

  const layout = useRef<StoryLayout>({
    stops: [0, 0.25, 0.5, 0.75, 1],
    sectionTops: [0, 0, 0, 0, 0],
    height: 0,
    story: null,
  });

  const measure = useCallback(() => {
    const story = layout.current.story;
    const viewport = window.innerHeight || 1;
    if (!story) return;
    const height = story.offsetHeight;
    const travel = Math.max(1, height - viewport);
    const tops = chapters.map((chapter) => story.querySelector<HTMLElement>(`#${chapter.id}`)?.offsetTop ?? 0);
    layout.current.height = height;
    layout.current.sectionTops = tops;
    layout.current.stops = tops.map((top) => Math.min(1, top / travel));
  }, []);

  const syncFromWindow = useCallback(
    (snap = false) => {
      const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      const offset = Math.min(1, Math.max(0, window.scrollY / maxScroll));
      scrollTargetRef.current = offset;
      scrollProgressRef.current = offset;
      if (snap) scrollOffsetRef.current = offset;
      invalidateRef.current?.();

      const marker = window.scrollY + window.innerHeight * 0.36;
      let next = 0;
      layout.current.sectionTops.forEach((top, index) => {
        if (top <= marker) next = index;
      });
      if (offset >= 0.992) next = chapters.length - 1;
      if (next !== activeRef.current) {
        activeRef.current = next;
        onActiveChange(next);
      }
    },
    [onActiveChange, scrollProgressRef],
  );

  const storyRef = useCallback(
    (node: HTMLElement | null) => {
      layout.current.story = node;
      if (node) {
        measure();
        syncFromWindow(true);
      }
    },
    [measure, syncFromWindow],
  );

  useLayoutEffect(() => {
    measure();
    syncFromWindow(true);
    const story = layout.current.story;
    const observer = new ResizeObserver(() => {
      measure();
      syncFromWindow(false);
    });
    if (story) observer.observe(story);
    observer.observe(document.documentElement);
    return () => observer.disconnect();
  }, [measure, syncFromWindow]);

  useEffect(() => {
    controllerRef.current = {
      jumpTo(index) {
        measure();
        const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
        const targetTop = Math.min(layout.current.sectionTops[index] ?? 0, maxScroll);
        const targetOffset = Math.min(1, Math.max(0, targetTop / maxScroll));
        window.scrollTo({ top: targetTop, behavior: 'instant' });
        scrollTargetRef.current = targetOffset;
        scrollOffsetRef.current = targetOffset;
        scrollProgressRef.current = targetOffset;
        activeRef.current = index;
        onActiveChange(index);
        invalidateRef.current?.();
      },
    };

    const onScroll = () => syncFromWindow(false);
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
    window.addEventListener('resize', onResize, { passive: true });
    window.addEventListener('pointermove', onPointerMove, { passive: true });

    return () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('pointermove', onPointerMove);
      controllerRef.current = null;
    };
  }, [controllerRef, measure, onActiveChange, scrollProgressRef, syncFromWindow]);

  return (
    <>
      <div className="ifl-stage" aria-hidden="true">
        <SceneErrorBoundary onError={onFailure}>
          <Canvas
            className="ifl-canvas"
            dpr={[1, 1.25]}
            gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }}
            camera={{ position: [0, 0.2, 9.6], fov: 36, near: 0.1, far: 140 }}
            onCreated={({ gl, invalidate }) => {
              invalidateRef.current = invalidate;
              if ('transmissionResolutionScale' in gl) {
                (gl as typeof gl & { transmissionResolutionScale: number }).transmissionResolutionScale = 0.5;
              }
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
            />
          </Canvas>
        </SceneErrorBoundary>
      </div>
      <Story ref={storyRef} variant="immersive" onJump={onJump} />
    </>
  );
}
