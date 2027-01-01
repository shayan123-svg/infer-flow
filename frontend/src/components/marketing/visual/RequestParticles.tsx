'use client';

import { useFrame } from '@react-three/fiber';
import { useMemo, useRef } from 'react';
import { CubicBezierCurve3, InstancedMesh, LineCurve3, Object3D, Vector3 } from 'three';
import type { GatewayView } from '../model/gateway';
import { providerCurve } from './curves';
import { APP, CACHE, PROVIDER_NODES, ROUTER } from './layout';

const COUNT = 28;
const CACHE_SHARE = 0.3; // fraction of a trip spent reaching the cache
const ROUTER_SHARE = 0.55;

/** One instanced mesh; each dot is a request travelling the real path. */
export function RequestParticles({ view }: { view: GatewayView }) {
  const mesh = useRef<InstancedMesh>(null);
  const dummy = useMemo(() => new Object3D(), []);
  const point = useMemo(() => new Vector3(), []);
  const paths = useMemo(() => {
    const app = new Vector3(APP[0], APP[1] - 0.3, 0.1);
    const cache = new Vector3(CACHE[0], CACHE[1], 0.1);
    return {
      inbound: new LineCurve3(app, cache),
      toRouter: new LineCurve3(cache, new Vector3(ROUTER[0], ROUTER[1], 0.1)),
      cached: new CubicBezierCurve3(cache, new Vector3(-1.9, CACHE[1], 0.4), new Vector3(-1.9, APP[1], 0.4), app),
      providers: new Map(PROVIDER_NODES.map((p) => [p.id, providerCurve(p.x)])),
    };
  }, []);

  useFrame(({ clock }) => {
    if (!mesh.current) return;
    const online = PROVIDER_NODES.filter((p) => !view.offline.includes(p.id));
    for (let i = 0; i < COUNT; i += 1) {
      const t = (clock.elapsedTime * 0.22 + i / COUNT) % 1;
      const hit = view.mode === 'cache-hit' || (view.mode === 'flow' && i % 4 === 0);
      const target = view.target ?? (view.mode === 'routing' ? null : online[i % online.length]?.id);
      const providerPath = target ? paths.providers.get(target) : undefined;
      let visible = true;
      if (t < CACHE_SHARE) paths.inbound.getPoint(t / CACHE_SHARE, point);
      else if (hit) paths.cached.getPoint((t - CACHE_SHARE) / (1 - CACHE_SHARE), point);
      else if (t < ROUTER_SHARE) paths.toRouter.getPoint((t - CACHE_SHARE) / (ROUTER_SHARE - CACHE_SHARE), point);
      else if (providerPath) providerPath.getPoint((t - ROUTER_SHARE) / (1 - ROUTER_SHARE), point);
      else visible = false;
      dummy.position.copy(point);
      dummy.scale.setScalar(visible ? 1 : 0);
      dummy.updateMatrix();
      mesh.current.setMatrixAt(i, dummy.matrix);
    }
    mesh.current.instanceMatrix.needsUpdate = true;
  });

  return (
    <instancedMesh ref={mesh} args={[undefined, undefined, COUNT]} frustumCulled={false}>
      <sphereGeometry args={[0.07, 10, 10]} />
      <meshBasicMaterial color="#ff8a75" />
    </instancedMesh>
  );
}
