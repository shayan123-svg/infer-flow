'use client';

import { Html, Line, RoundedBox } from '@react-three/drei';
import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Group } from 'three';
import type { GatewayMode, GatewayView } from '../model/gateway';
import { APP, CACHE, PROVIDER_NODES, PROVIDER_Y, ROUTER } from './layout';
import { providerCurve } from './curves';
import { RequestParticles } from './RequestParticles';
import styles from './visual.module.css';

const CORAL = '#ff6b5b';
const STEEL = '#3a4d75';
const CREAM = '#f4ede0';

/* Small vertical camera shift so the part being explained sits near the middle. */
const FOCUS_Y: Record<GatewayMode, number> = {
  flow: 0, providers: -0.3, security: 0.1, routing: -0.3, 'cache-hit': 0.3, 'cache-miss': 0.1,
};

function Label({ x, y, children }: { x: number; y: number; children: string }) {
  return (
    <Html center position={[x, y, 0]} zIndexRange={[1, 0]}>
      <span className={styles.htmlLabel}>{children}</span>
    </Html>
  );
}

export function GatewayScene({ view }: { view: GatewayView }) {
  const rig = useRef<Group>(null);
  const aspect = useThree((s) => s.size.width / Math.max(1, s.size.height));
  const hit = view.mode === 'cache-hit';
  const fit = Math.min(1, aspect / 0.85);

  // drei leaves the first <Html> label empty on initial mount; remounting it once fills it.
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  useFrame(({ pointer }, delta) => {
    if (!rig.current) return;
    const ease = 1 - Math.exp(-delta * 3);
    rig.current.position.y += (-FOCUS_Y[view.mode] - rig.current.position.y) * ease;
    rig.current.rotation.y += (pointer.x * 0.12 - rig.current.rotation.y) * ease;
  });

  return (
    <group scale={fit}>
      <ambientLight intensity={1.1} />
      <directionalLight position={[4, 6, 6]} intensity={1.8} />
      <pointLight position={[0, 0.4, 2]} color={CORAL} intensity={6} />
      <group ref={rig}>
        <RoundedBox args={[1.5, 0.55, 0.5]} radius={0.12} position={[APP[0], APP[1], 0]}>
          <meshStandardMaterial color={CREAM} />
        </RoundedBox>
        <Label key={String(mounted)} x={APP[0]} y={APP[1] + 0.55}>Your app</Label>

        {/* Gateway shell: everything inside it is InferFlow. */}
        <RoundedBox args={[2.8, 3.1, 1.2]} radius={0.3} position={[0, 0.45, 0]}>
          <meshStandardMaterial color={STEEL} transparent opacity={0.16} depthWrite={false} />
        </RoundedBox>
        <Label x={-2.2} y={0.45}>InferFlow</Label>

        {view.mode === 'security' && <SecurityBoundary />}

        <mesh position={[CACHE[0], CACHE[1], 0]} rotation={[Math.PI / 2.4, 0, 0]}>
          <torusGeometry args={[0.42, 0.1, 16, 48]} />
          <meshStandardMaterial color={hit ? CORAL : STEEL} emissive={hit ? CORAL : '#000000'} emissiveIntensity={0.5} />
        </mesh>
        <Label x={1.95} y={CACHE[1]}>Cache check</Label>

        <mesh position={[ROUTER[0], ROUTER[1], 0]}>
          <octahedronGeometry args={[0.55]} />
          <meshStandardMaterial color={view.mode === 'routing' ? CORAL : STEEL} metalness={0.5} roughness={0.35} flatShading />
        </mesh>
        <Label x={1.95} y={ROUTER[1]}>Router</Label>

        <Line points={[[0, APP[1] - 0.3, 0], [0, CACHE[1], 0], [0, ROUTER[1], 0]]} color={CREAM} lineWidth={1} transparent opacity={0.35} />

        {PROVIDER_NODES.map((p, index) => {
          const offline = view.offline.includes(p.id);
          const selected = view.target === p.id;
          return (
            <group key={p.id}>
              <Line points={providerCurve(p.x).getPoints(32)} color={selected ? CORAL : CREAM} lineWidth={selected ? 2 : 1} transparent opacity={offline ? 0.08 : selected ? 0.9 : 0.25} />
              <RoundedBox args={[1.05, 0.6, 0.6]} radius={0.1} position={[p.x, PROVIDER_Y, 0]}>
                <meshStandardMaterial color={selected ? CORAL : offline ? '#2a2f3d' : STEEL} />
              </RoundedBox>
              <Label x={p.x} y={PROVIDER_Y - (index % 2 ? 1 : 0.62)}>{offline ? `${p.label} (offline)` : p.label}</Label>
            </group>
          );
        })}
        <RequestParticles view={view} />
      </group>
    </group>
  );
}

function SecurityBoundary() {
  const points = useMemo(() => {
    const corners: [number, number][] = [[-1.7, 2.25], [1.7, 2.25], [1.7, -1.35], [-1.7, -1.35], [-1.7, 2.25]];
    return corners.map(([x, y]) => [x, y, 0.7] as [number, number, number]);
  }, []);
  return <Line points={points} color={CORAL} lineWidth={2} dashed dashSize={0.18} gapSize={0.1} />;
}

