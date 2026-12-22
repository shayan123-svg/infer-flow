'use client';

import { useFrame } from '@react-three/fiber';
import gsap from 'gsap';
import { useEffect, useLayoutEffect, useMemo, useRef, type MutableRefObject } from 'react';
import {
  CatmullRomCurve3,
  Group,
  InstancedMesh,
  Mesh,
  MeshBasicMaterial,
  Object3D,
  TubeGeometry,
  Vector3,
} from 'three';
import { chamferedDisc, chamferedRing, createCoralChannel, lathe, setCoral, smooth, type Mats } from './materials';

/* ------------------------------------------------------------------------------------------
 * InferFlow Core: a machined LLM gateway.
 * Request enters the top intake lens -> drops through Auth, Policy and Router layers inside a
 * smoked-glass sleeve -> the rotary Router ring indexes to the chosen provider -> the request
 * exits through that egress port to the provider node.
 * ---------------------------------------------------------------------------------------- */

const PLINTH_TOP = -1.26;
const CAP_BASE = 1.12;
const DROP_TOP = 1.5;
const DROP_BOTTOM = -1.47;
const RING_Y = [0.62, 0, -0.62] as const; // Auth, Policy, Router
const RING_INNER = 0.24;
const RING_OUTER = 0.74;

const NODES = [
  new Vector3(2.1, 0.95, -1.15),
  new Vector3(2.45, -0.42, 0.42),
  new Vector3(1.6, -1.55, 1.3),
  new Vector3(-1.55, -1.35, 1.05),
  new Vector3(-1.35, 1.0, -1.55),
];

const wrapAngle = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));

function buildGeometries() {
  const plinth = lathe(
    [
      [0, 0],
      [1.12, 0],
      [1.18, 0.045],
      [1.18, 0.16],
      [1.15, 0.19],
      [1.15, 0.225],
      [1.19, 0.255],
      [1.19, 0.37],
      [1.13, 0.425],
      [1.04, 0.425],
      [1.04, 0.46],
      [0, 0.46],
    ],
    128,
  );
  const cap = lathe(
    [
      [0, 0],
      [1.0, 0],
      [1.06, 0.05],
      [1.06, 0.22],
      [1.02, 0.26],
      [0.9, 0.275],
      [0.84, 0.32],
      [0.32, 0.32],
      [0.29, 0.29],
      [0, 0.29],
    ],
    128,
  );
  const sleeve = lathe(
    [
      [0.975, 0],
      [1.0, 0],
      [1.0, CAP_BASE - PLINTH_TOP],
      [0.975, CAP_BASE - PLINTH_TOP],
      [0.975, 0],
    ],
    128,
  );
  const ring = chamferedRing(RING_INNER, RING_OUTER, 0.13, 0.024);
  const collar = chamferedRing(0.11, 0.18, 0.08, 0.015, 48);
  const puck = chamferedDisc(0.24, 0.12, 0.026, 64);
  const puckLens = chamferedDisc(0.17, 0.035, 0.01, 48);
  const lens = chamferedDisc(0.26, 0.05, 0.014, 64);

  const ingress = new CatmullRomCurve3([
    new Vector3(-3.8, 2.85, -2.3),
    new Vector3(-1.9, 2.75, -1.0),
    new Vector3(-0.55, 2.2, -0.1),
    new Vector3(0, 1.8, 0),
    new Vector3(0, DROP_TOP, 0),
  ]);
  const egress = NODES.map((node) => {
    const dir = new Vector3(node.x, 0, node.z).normalize();
    const port = dir.clone().multiplyScalar(1.2).setY(DROP_BOTTOM);
    const out = dir.clone().multiplyScalar(1.65).setY(DROP_BOTTOM - 0.06);
    const approach = node.clone().lerp(out, 0.35).add(new Vector3(0, 0.18, 0));
    return new CatmullRomCurve3([new Vector3(0, DROP_BOTTOM, 0), port, out, approach, node.clone().add(new Vector3(0, -0.07, 0))]);
  });

  return {
    plinth,
    cap,
    sleeve,
    ring,
    collar,
    puck,
    puckLens,
    lens,
    ingress,
    egress,
    ingressTube: new TubeGeometry(ingress, 96, 0.0045, 6, false),
    egressTubes: egress.map((c) => new TubeGeometry(c, 96, 0.0045, 6, false)),
    egressDirs: NODES.map((n) => new Vector3(n.x, 0, n.z).normalize()),
  };
}

/** Instanced ring of small parts (ticks, knurls, pins): one draw call each. */
function useRadialInstances(
  ref: MutableRefObject<InstancedMesh | null>,
  count: number,
  place: (dummy: Object3D, i: number) => void,
) {
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const dummy = new Object3D();
    for (let i = 0; i < count; i += 1) {
      dummy.position.set(0, 0, 0);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(1, 1, 1);
      place(dummy, i);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
  }, [ref, count, place]);
}

export function InferFlowCore({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const geo = useMemo(buildGeometries, []);
  useEffect(
    () => () => {
      Object.values(geo).forEach((g) => {
        if (Array.isArray(g)) g.forEach((x) => (x as { dispose?: () => void }).dispose?.());
        else (g as { dispose?: () => void }).dispose?.();
      });
    },
    [geo],
  );

  // Per-part coral channels (driven every frame).
  const ch = useMemo(
    () => ({
      rings: RING_Y.map(() => createCoralChannel(1.4)),
      intake: createCoralChannel(1.6),
      plinth: createCoralChannel(1.8),
      nodes: NODES.map(() => createCoralChannel(0.8)),
    }),
    [],
  );
  useEffect(
    () => () => {
      [...ch.rings, ch.intake, ch.plinth, ...ch.nodes].forEach((m) => m.dispose());
    },
    [ch],
  );

  const base = useRef<Group>(null);
  const lift = useRef<Group>(null);
  const haloTilt = useRef<Group>(null);
  const haloA = useRef<Group>(null);
  const haloB = useRef<Group>(null);
  const ringRefs = useRef<(Group | null)[]>([]);
  const nodeRefs = useRef<(Group | null)[]>([]);
  const packet = useRef<Mesh>(null);
  const trail = useRef<InstancedMesh>(null);
  const ticks = useRef<(InstancedMesh | null)[]>([]);
  const knurl = useRef<InstancedMesh>(null);
  const haloTicks = useRef<InstancedMesh>(null);

  const st = useRef({ s: 0, visible: 0, route: 0, router: 0, r1: 0, r2: 0, intro: 0 });
  const flash = useRef(NODES.map(() => 0));
  const scrollTl = useRef<gsap.core.Timeline | null>(null);
  const tmp = useMemo(() => ({ v: new Vector3(), dummy: new Object3D() }), []);

  /* Instanced detail placement */
  const placeTick = useMemo(
    () => (d: Object3D, i: number) => {
      const a = (i / 60) * Math.PI * 2;
      const major = i % 5 === 0;
      const r = major ? 0.6 : 0.63;
      d.position.set(Math.cos(a) * r, 0.067, Math.sin(a) * r);
      d.rotation.y = -a;
      d.scale.set(major ? 0.13 : 0.07, 1, 1);
    },
    [],
  );
  const placeKnurl = useMemo(
    () => (d: Object3D, i: number) => {
      const a = (i / 144) * Math.PI * 2;
      d.position.set(Math.cos(a) * 1.064, CAP_BASE + 0.135, Math.sin(a) * 1.064);
      d.rotation.y = -a;
    },
    [],
  );
  const placeHaloTick = useMemo(
    () => (d: Object3D, i: number) => {
      const a = (i / 120) * Math.PI * 2;
      const major = i % 10 === 0;
      const r = 1.86 + (major ? 0.05 : 0.03);
      d.position.set(Math.cos(a) * r, Math.sin(a) * r, 0);
      d.rotation.z = a;
      d.scale.set(major ? 1.8 : 1, 1, 1);
    },
    [],
  );
  useRadialInstances({ current: null }, 0, placeTick); // keeps hook order stable for lint
  useRadialInstances(knurl, 144, placeKnurl);
  useRadialInstances(haloTicks, 120, placeHaloTick);
  useLayoutEffect(() => {
    ticks.current.forEach((mesh) => {
      if (!mesh) return;
      const dummy = new Object3D();
      for (let i = 0; i < 60; i += 1) {
        dummy.position.set(0, 0, 0);
        dummy.rotation.set(0, 0, 0);
        dummy.scale.set(1, 1, 1);
        placeTick(dummy, i);
        dummy.updateMatrix();
        mesh.setMatrixAt(i, dummy.matrix);
      }
      mesh.instanceMatrix.needsUpdate = true;
    });
  }, [placeTick]);

  /* GSAP choreography: intro settle + endless request cycle + scroll-scrubbed departure */
  useLayoutEffect(() => {
    const s = st.current;
    const intro = gsap.to(s, { intro: 1, duration: 2.4, ease: 'expo.out', delay: 0.15 });

    let current: gsap.core.Timeline | null = null;
    const cycle = () => {
      const route = s.route;
      const dir = geo.egressDirs[route];
      const target = s.router + wrapAngle(Math.atan2(-dir.z, dir.x) - s.router);
      current = gsap
        .timeline({
          onComplete: () => {
            s.route = (route + 1) % NODES.length;
            cycle();
          },
        })
        .set(s, { s: 0, visible: 1 })
        .to(s, { s: 1, duration: 1.2, ease: 'power1.in' })
        .to(s, { s: 2, duration: 1.1, ease: 'none' })
        .to(s, { r1: s.r1 + Math.PI / 6, duration: 0.42, ease: 'power2.inOut' }, 1.42)
        .to(s, { r2: s.r2 - Math.PI / 8, duration: 0.42, ease: 'power2.inOut' }, 1.8)
        .to(s, { router: target, duration: 0.8, ease: 'power3.inOut' }, 1.25)
        .to(s, { s: 3, duration: 1.15, ease: 'power2.out' }, 2.3)
        .call(() => {
          flash.current[route] = 1;
        }, [], 3.42)
        .set(s, { visible: 0 }, 3.45)
        .to({}, { duration: 0.75 });
    };
    const start = gsap.delayedCall(1.4, cycle);

    if (lift.current && haloTilt.current) {
      scrollTl.current = gsap
        .timeline({ paused: true })
        .to(lift.current.position, { y: 1.25, ease: 'power1.in', duration: 1 }, 0)
        .to(lift.current.rotation, { y: 0.5, ease: 'none', duration: 1 }, 0)
        .to(haloTilt.current.rotation, { x: -Math.PI / 2 + 0.62, ease: 'power1.inOut', duration: 1 }, 0);
    }

    return () => {
      intro.kill();
      start.kill();
      current?.kill();
      scrollTl.current?.kill();
      scrollTl.current = null;
    };
  }, [geo]);

  const pathPoint = (stage: number, route: number, out: Vector3) => {
    if (stage <= 1) return geo.ingress.getPointAt(Math.max(0, stage), out);
    if (stage <= 2) return out.set(0, DROP_TOP + (DROP_BOTTOM - DROP_TOP) * (stage - 1), 0);
    return geo.egress[route].getPointAt(Math.min(1, stage - 2), out);
  };

  useFrame((state, delta) => {
    const s = st.current;
    const time = state.clock.elapsedTime;
    const compact = state.size.width < 820;
    const aspect = state.size.width / Math.max(1, state.size.height);

    // Responsive placement + visibility culling so offscreen transmission passes are skipped.
    if (base.current) {
      base.current.visible = clockRef.current < 1.45;
      if (!base.current.visible) return;
      if (compact) {
        base.current.position.set(0, 1.62, 0);
        base.current.scale.setScalar(0.7);
      } else {
        base.current.position.set(Math.min(3.2, 3.12 * aspect * 0.54), -0.08, 0);
        base.current.scale.setScalar(1);
      }
    }

    scrollTl.current?.progress(smooth(0.02, 0.95, clockRef.current));

    // Intro: layers settle from an exploded stack, halos and nodes ease in.
    const k = s.intro;
    ringRefs.current.forEach((ring, i) => {
      if (!ring) return;
      ring.position.y = RING_Y[i] + (1 - k) * (i - 1) * -0.55;
      ring.rotation.y = i === 0 ? s.r1 : i === 1 ? s.r2 : s.router;
    });
    if (haloA.current) {
      haloA.current.rotation.z = time * 0.035;
      haloA.current.scale.setScalar(0.9 + 0.1 * k);
    }
    if (haloB.current) {
      haloB.current.rotation.z = -time * 0.022;
      haloB.current.scale.setScalar(0.88 + 0.12 * k);
    }
    nodeRefs.current.forEach((node, i) => {
      if (!node) return;
      const nk = smooth(0.15 + i * 0.1, 0.65 + i * 0.1, k);
      node.scale.setScalar(Math.max(0.001, nk));
    });

    // Request packet + streak trail.
    const visible = s.visible > 0.5;
    if (packet.current) {
      packet.current.visible = visible;
      if (visible) pathPoint(s.s, s.route, packet.current.position);
    }
    if (trail.current) {
      for (let i = 0; i < 12; i += 1) {
        const stage = s.s - (i + 1) * 0.022;
        if (!visible || stage < 0) {
          tmp.dummy.scale.setScalar(0.0001);
        } else {
          pathPoint(stage, s.route, tmp.dummy.position);
          tmp.dummy.scale.setScalar(1 - (i + 1) / 13);
        }
        tmp.dummy.updateMatrix();
        trail.current.setMatrixAt(i, tmp.dummy.matrix);
      }
      trail.current.instanceMatrix.needsUpdate = true;
    }

    // Layers light up as the request passes through them.
    const py = visible && s.s > 1 && s.s < 2 ? DROP_TOP + (DROP_BOTTOM - DROP_TOP) * (s.s - 1) : 99;
    ch.rings.forEach((m, i) => {
      const d = (py - RING_Y[i]) / 0.11;
      setCoral(m, 0.9 + 7 * Math.exp(-d * d) + (i === 2 ? 0.6 : 0));
    });
    const intakeHit = visible ? Math.exp(-(((s.s - 1) / 0.06) ** 2)) : 0;
    setCoral(ch.intake, 1.3 + 6 * intakeHit);
    const plinthHit = visible ? Math.exp(-(((s.s - 2) / 0.08) ** 2)) : 0;
    setCoral(ch.plinth, 1.5 + 4 * plinthHit);
    flash.current.forEach((f, i) => {
      setCoral(ch.nodes[i], 0.7 + 7 * f);
      flash.current[i] = Math.max(0, f - delta * 1.4);
    });
  });

  const routeTubes = geo.egressTubes;

  return (
    <group ref={base}>
      <group ref={lift}>
        {/* Soft contact shadow */}
        <mesh position={[0, -1.78, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
          <planeGeometry args={[4.8, 4.8]} />
        </mesh>

        {/* Plinth: lathe-machined graphite with groove + coral seam */}
        <mesh geometry={geo.plinth} material={mats.graphite} position={[0, -1.72, 0]} />
        <mesh position={[0, PLINTH_TOP + 0.002, 0]} rotation={[Math.PI / 2, 0, 0]} material={ch.plinth}>
          <torusGeometry args={[1.045, 0.0055, 8, 160]} />
        </mesh>

        {/* Egress ports on the plinth wall */}
        {geo.egressDirs.map((dir, i) => (
          <group key={i} position={[dir.x * 1.185, -1.47, dir.z * 1.185]} rotation={[0, Math.atan2(dir.x, dir.z), 0]}>
            <mesh rotation={[0, 0, 0]} material={mats.titanium}>
              <torusGeometry args={[0.045, 0.01, 10, 32]} />
            </mesh>
            <mesh rotation={[Math.PI / 2, 0, 0]} material={mats.recess}>
              <cylinderGeometry args={[0.038, 0.038, 0.03, 24]} />
            </mesh>
          </group>
        ))}

        {/* Structural rails */}
        {[0.25, 0.75, 1.25, 1.75].map((q) => (
          <mesh
            key={q}
            position={[Math.cos(q * Math.PI) * 0.88, (PLINTH_TOP + CAP_BASE) / 2, Math.sin(q * Math.PI) * 0.88]}
            material={mats.titanium}
          >
            <cylinderGeometry args={[0.017, 0.017, CAP_BASE - PLINTH_TOP, 16]} />
          </mesh>
        ))}

        {/* Glass spine with titanium collars */}
        <mesh position={[0, (PLINTH_TOP + CAP_BASE) / 2, 0]} material={mats.clearGlass}>
          <cylinderGeometry args={[0.105, 0.105, CAP_BASE - PLINTH_TOP, 32]} />
        </mesh>

        {/* Internal layers: Auth / Policy / Router */}
        {RING_Y.map((y, i) => (
          <group
            key={y}
            ref={(el) => {
              ringRefs.current[i] = el;
            }}
            position={[0, y, 0]}
          >
            <mesh geometry={geo.ring} material={i === 1 ? mats.titanium : mats.graphite} />
            <mesh geometry={geo.collar} material={mats.titanium} />
            <instancedMesh
              ref={(el) => {
                ticks.current[i] = el;
              }}
              args={[undefined, undefined, 60]}
              material={i === 1 ? mats.graphite : mats.titanium}
            >
              <boxGeometry args={[1, 0.006, 0.008]} />
            </instancedMesh>
            <mesh rotation={[Math.PI / 2, 0, 0]} material={ch.rings[i]}>
              <torusGeometry args={[RING_OUTER + 0.004, 0.0045, 8, 128]} />
            </mesh>
            {i === 2 ? (
              <mesh position={[RING_OUTER + 0.02, 0, 0]} material={mats.coralHot}>
                <boxGeometry args={[0.05, 0.05, 0.11]} />
              </mesh>
            ) : null}
          </group>
        ))}

        {/* Smoked glass sleeve */}
        <mesh geometry={geo.sleeve} material={mats.smokedGlass} position={[0, PLINTH_TOP, 0]} />

        {/* Cap: knurled band, ports, intake lens */}
        <mesh geometry={geo.cap} material={mats.graphite} position={[0, CAP_BASE, 0]} />
        <instancedMesh ref={knurl} args={[undefined, undefined, 144]} material={mats.graphiteMatte}>
          <boxGeometry args={[0.014, 0.12, 0.02]} />
        </instancedMesh>
        <mesh position={[0, CAP_BASE - 0.002, 0]} rotation={[Math.PI / 2, 0, 0]} material={mats.coralDim}>
          <torusGeometry args={[0.99, 0.004, 8, 160]} />
        </mesh>
        {Array.from({ length: 8 }).map((_, i) => {
          const a = (i / 8) * Math.PI * 2 + Math.PI / 8;
          return (
            <group key={i} position={[Math.cos(a) * 0.62, CAP_BASE + 0.322, Math.sin(a) * 0.62]}>
              <mesh rotation={[Math.PI / 2, 0, 0]} material={mats.titanium}>
                <torusGeometry args={[0.05, 0.011, 10, 32]} />
              </mesh>
              <mesh material={mats.recess}>
                <cylinderGeometry args={[0.042, 0.042, 0.02, 24]} />
              </mesh>
              {i % 3 === 0 ? (
                <mesh position={[0, 0.004, 0]} material={mats.led}>
                  <sphereGeometry args={[0.012, 12, 12]} />
                </mesh>
              ) : null}
            </group>
          );
        })}
        <mesh geometry={geo.lens} material={mats.clearGlass} position={[0, CAP_BASE + 0.31, 0]} />
        <mesh position={[0, CAP_BASE + 0.322, 0]} rotation={[Math.PI / 2, 0, 0]} material={ch.intake}>
          <torusGeometry args={[0.275, 0.006, 8, 96]} />
        </mesh>

        {/* Concentric halo rings */}
        <group ref={haloTilt} position={[0, 0.05, 0]} rotation={[-Math.PI / 2 + 0.3, 0, 0.1]}>
          <group ref={haloA}>
            <mesh material={mats.haloGlass}>
              <ringGeometry args={[1.47, 1.6, 160]} />
            </mesh>
            <mesh material={mats.titanium}>
              <torusGeometry args={[1.6, 0.0042, 8, 200]} />
            </mesh>
            <mesh material={mats.titanium}>
              <torusGeometry args={[1.47, 0.003, 8, 200]} />
            </mesh>
          </group>
          <group ref={haloB}>
            <mesh material={mats.titanium}>
              <torusGeometry args={[1.86, 0.0048, 8, 220]} />
            </mesh>
            <instancedMesh ref={haloTicks} args={[undefined, undefined, 120]} material={mats.titanium}>
              <boxGeometry args={[0.03, 0.005, 0.004]} />
            </instancedMesh>
            <mesh position={[1.86, 0, 0]} material={mats.coral}>
              <sphereGeometry args={[0.022, 16, 16]} />
            </mesh>
          </group>
        </group>

        {/* Data connections */}
        <mesh geometry={geo.ingressTube} material={mats.hairline} />
        {routeTubes.map((tube, i) => (
          <mesh key={i} geometry={tube} material={mats.hairline} />
        ))}

        {/* Provider nodes: docked machined pucks */}
        {NODES.map((pos, i) => (
          <group
            key={i}
            ref={(el) => {
              nodeRefs.current[i] = el;
            }}
            position={pos}
            rotation={[0.18, 0, 0]}
          >
            <mesh geometry={geo.puck} material={mats.graphite} />
            <mesh geometry={geo.puckLens} material={mats.frostedGlass} position={[0, 0.072, 0]} />
            <mesh position={[0, 0.06, 0]} rotation={[Math.PI / 2, 0, 0]} material={mats.titanium}>
              <torusGeometry args={[0.236, 0.006, 8, 64]} />
            </mesh>
            <mesh position={[0, 0.093, 0]} rotation={[Math.PI / 2, 0, 0]} material={ch.nodes[i]}>
              <torusGeometry args={[0.1, 0.006, 8, 48]} />
            </mesh>
          </group>
        ))}

        {/* Request packet */}
        <mesh ref={packet} material={mats.coralHot} visible={false}>
          <sphereGeometry args={[0.034, 20, 20]} />
        </mesh>
        <instancedMesh ref={trail} args={[undefined, undefined, 12]} material={mats.coral} frustumCulled={false}>
          <sphereGeometry args={[0.026, 12, 12]} />
        </instancedMesh>
      </group>
    </group>
  );
}

export type { MeshBasicMaterial };
