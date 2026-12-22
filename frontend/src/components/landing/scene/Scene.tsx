'use client';

import { RoundedBox } from '@react-three/drei';
import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useMemo, useRef, type MutableRefObject } from 'react';
import {
  AdditiveBlending,
  CanvasTexture,
  CatmullRomCurve3,
  Group,
  MathUtils,
  Mesh,
  MeshBasicMaterial,
  SRGBColorSpace,
  TubeGeometry,
  Vector3,
} from 'three';
import { Backdrop } from './Backdrop';
import { InferFlowCore } from './InferFlowCore';
import { chamferedDisc, chamferedRing, createCoralChannel, setCoral, smooth, useMaterials, type Mats } from './materials';
import { StudioEffects, StudioLights } from './Studio';

export type StoryLayout = {
  stops: number[];
  sectionTops: number[];
  height: number;
  story: HTMLElement | null;
};

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

function storyClock(offset: number, stops: number[]) {
  for (let i = 0; i < stops.length - 1; i += 1) {
    const start = stops[i];
    const end = stops[i + 1];
    if (offset <= end) return i + (end > start ? clamp01((offset - start) / (end - start)) : 1);
  }
  return stops.length - 1;
}

function sampleKeys(keys: Vector3[], t: number, out: Vector3) {
  const index = Math.min(keys.length - 2, Math.max(0, Math.floor(t)));
  const local = smooth(0, 1, t - index);
  return out.copy(keys[index]).lerp(keys[index + 1], local);
}

/* Vertical section anchors along the continuous 3D pipeline */
const Y_HERO = 0;
const Y_PROVIDERS = -11.5;
const Y_SECURITY = -23.0;
const Y_ROUTING = -34.4;
const Y_CHIP = -38.12;

/* Camera crane descending smoothly through all 5 connected stages */
const CAMERA_KEYS = [
  new Vector3(0.0, Y_HERO + 0.2, 9.6),
  new Vector3(0.55, Y_PROVIDERS + 1.8, 10.8),
  new Vector3(-0.55, Y_SECURITY + 0.68, 9.9),
  new Vector3(0.45, Y_ROUTING + 0.72, 10.4),
  new Vector3(0.0, -39.02, 10.35),
];

const LOOK_KEYS = [
  new Vector3(0.0, Y_HERO, 0),
  new Vector3(0.48, Y_PROVIDERS - 0.12, 0),
  new Vector3(0.1, Y_SECURITY - 0.08, 0),
  new Vector3(0.25, Y_ROUTING - 0.35, 0),
  new Vector3(0.0, -39.02, 0),
];

/* Shared machined padlock assembly */
function PadlockMesh({ mats, scale = 1 }: { mats: Mats; scale?: number }) {
  return (
    <group scale={scale}>
      <mesh position={[0, 0.24, 0]} material={mats.titanium}>
        <torusGeometry args={[0.19, 0.052, 16, 40, Math.PI]} />
      </mesh>
      <RoundedBox args={[0.56, 0.44, 0.18]} radius={0.07} smoothness={4} position={[0, -0.02, 0]} material={mats.graphite} />
      <RoundedBox args={[0.42, 0.32, 0.2]} radius={0.05} smoothness={3} position={[0, -0.02, 0]} material={mats.titanium} />
      <mesh position={[0, 0.02, 0.105]} material={mats.coral}>
        <cylinderGeometry args={[0.046, 0.046, 0.02, 20]} />
      </mesh>
      <mesh position={[0, -0.06, 0.105]} material={mats.coral}>
        <boxGeometry args={[0.04, 0.11, 0.02]} />
      </mesh>
    </group>
  );
}

/* ---------- SECTION 02: Provider Connection Isometric Network ---------- */

const PROVIDER_NODES = [
  { pos: new Vector3(-3.0, 1.35, -1.3), entry: new Vector3(-6.2, 2.75, -2.4), hasCap: false },
  { pos: new Vector3(1.5, 1.45, -1.4), entry: new Vector3(4.9, 2.85, -2.5), hasCap: true },
  { pos: new Vector3(-3.3, -1.45, 1.3), entry: new Vector3(-6.6, -2.7, 2.5), hasCap: true },
  { pos: new Vector3(1.75, -1.45, 1.15), entry: new Vector3(5.2, -2.8, 2.3), hasCap: false },
];

function ProviderNetwork({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const hubCore = useRef<Group>(null);
  const sparks = useRef<(Mesh | null)[]>([]);

  const { outerCurves, innerCurves, outerGeo, outerGlowGeo, innerGeo, innerGlowGeo, capDisc } = useMemo(() => {
    const oCurves = PROVIDER_NODES.map((n) => new CatmullRomCurve3([n.entry, n.entry.clone().lerp(n.pos, 0.5), n.pos]));
    const iCurves = PROVIDER_NODES.map((n) => {
      const mid = n.pos.clone().multiplyScalar(0.5);
      mid.y += n.pos.y > 0 ? -0.25 : 0.25;
      return new CatmullRomCurve3([n.pos, mid, new Vector3(-0.65, 0, 0)]);
    });
    return {
      outerCurves: oCurves,
      innerCurves: iCurves,
      outerGeo: oCurves.map((c) => new TubeGeometry(c, 36, 0.015, 8, false)),
      outerGlowGeo: oCurves.map((c) => new TubeGeometry(c, 36, 0.055, 10, false)),
      innerGeo: iCurves.map((c) => new TubeGeometry(c, 42, 0.018, 8, false)),
      innerGlowGeo: iCurves.map((c) => new TubeGeometry(c, 42, 0.068, 10, false)),
      capDisc: chamferedDisc(0.39, 0.075, 0.015, 48),
    };
  }, []);

  useEffect(
    () => () => {
      [...outerGeo, ...outerGlowGeo, ...innerGeo, ...innerGlowGeo, capDisc].forEach((g) => g.dispose());
    },
    [outerGeo, outerGlowGeo, innerGeo, innerGlowGeo, capDisc],
  );

  useFrame((state, delta) => {
    const c = clockRef.current;
    if (root.current) {
      root.current.visible = c > 0.35 && c < 2.35;
      if (!root.current.visible) return;
    }
    const time = state.clock.elapsedTime;
    if (hubCore.current) {
      hubCore.current.rotation.y += delta * 0.65;
      hubCore.current.rotation.x = Math.sin(time * 0.8) * 0.22;
    }
    sparks.current.forEach((mesh, idx) => {
      if (!mesh) return;
      const lane = idx % 4;
      const isInner = idx >= 4;
      const curve = isInner ? innerCurves[lane] : outerCurves[lane];
      const u = (time * (isInner ? 0.52 : 0.44) + lane * 0.23 + (isInner ? 0.45 : 0)) % 1;
      mesh.position.copy(curve.getPointAt(u));
      mesh.scale.setScalar(0.65 + Math.sin(u * Math.PI) * 0.55);
    });
  });

  const cornerOffsets = useMemo(
    () => [
      [-0.48, 0.48, 0.48],
      [0.48, 0.48, 0.48],
      [-0.48, 0.48, -0.48],
      [0.48, 0.48, -0.48],
      [-0.48, -0.48, 0.48],
      [0.48, -0.48, 0.48],
      [-0.48, -0.48, -0.48],
      [0.48, -0.48, -0.48],
    ],
    [],
  );

  return (
    <group ref={root} position={[-0.45, Y_PROVIDERS, 0]} scale={0.86}>
      {/* Central Gateway Hub */}
      <group position={[-0.116, 0, 0]} rotation={[0.18, Math.PI / 4, 0]}>
        <mesh position={[0, -1.16, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
          <planeGeometry args={[3.6, 3.6]} />
        </mesh>
        <RoundedBox args={[1.72, 0.28, 1.72]} radius={0.1} smoothness={4} position={[0, -0.92, 0]} material={mats.graphiteMatte} />
        <RoundedBox args={[1.76, 0.04, 1.76]} radius={0.02} smoothness={2} position={[0, -1.03, 0]} material={mats.coral} />
        {cornerOffsets.map(([cx, cy, cz], i) => (
          <RoundedBox key={i} args={[0.42, 0.42, 0.42]} radius={0.06} smoothness={3} position={[cx, cy, cz]} material={mats.graphite} />
        ))}
        {/* Precision titanium structural struts */}
        {[
          [0.52, 0, 0.52],
          [-0.52, 0, 0.52],
          [0.52, 0, -0.52],
          [-0.52, 0, -0.52],
        ].map(([sx, sy, sz], i) => (
          <mesh key={`s-${i}`} position={[sx, sy, sz]} material={mats.titanium}>
            <cylinderGeometry args={[0.018, 0.018, 1.0, 12]} />
          </mesh>
        ))}

        {/* Illuminated Coral inner core + gyro rings */}
        <group ref={hubCore}>
          <mesh material={mats.coral}>
            <octahedronGeometry args={[0.34, 0]} />
          </mesh>
          <mesh material={mats.coralHot}>
            <torusGeometry args={[0.52, 0.02, 10, 64]} />
          </mesh>
          <mesh rotation={[Math.PI / 2, 0.4, 0]} material={mats.titanium}>
            <torusGeometry args={[0.46, 0.015, 10, 64]} />
          </mesh>
        </group>
      </group>

      {/* 4 Isometric Provider Hardware Boxes */}
      {PROVIDER_NODES.map((node, index) => (
        <group key={index} position={node.pos} rotation={[0.15, Math.PI / 4, 0]}>
          <mesh position={[0, -0.62, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
            <planeGeometry args={[2.5, 2.5]} />
          </mesh>
          <RoundedBox args={[1.38, 0.52, 1.38]} radius={0.09} smoothness={4} position={[0, -0.28, 0]} material={mats.graphiteMatte} />
          <RoundedBox args={[1.4, 0.032, 1.4]} radius={0.016} smoothness={2} position={[0, -0.04, 0]} material={mats.titanium} />
          {[-0.22, 0, 0.22].map((lx) => (
            <mesh key={lx} position={[lx, -0.34, 0.7]} material={mats.led}>
              <boxGeometry args={[0.07, 0.036, 0.02]} />
            </mesh>
          ))}
          <RoundedBox
            args={[1.18, node.hasCap ? 0.34 : 0.72, 1.18]}
            radius={0.1}
            smoothness={4}
            position={[0, node.hasCap ? 0.16 : 0.34, 0]}
            material={mats.frostedGlass}
          />
          {node.hasCap ? (
            <mesh position={[0, 0.36, 0]} geometry={capDisc} material={mats.graphite} />
          ) : null}
        </group>
      ))}

      {/* Glowing Coral Conduits */}
      {outerGeo.map((geo, i) => (
        <group key={`o-${i}`}>
          <mesh geometry={geo} material={mats.coral} />
          <mesh geometry={outerGlowGeo[i]} material={mats.coralPlasma} />
        </group>
      ))}
      {innerGeo.map((geo, i) => (
        <group key={`i-${i}`}>
          <mesh geometry={geo} material={mats.coral} />
          <mesh geometry={innerGlowGeo[i]} material={mats.coralPlasma} />
        </group>
      ))}

      {/* Streaming Sparks */}
      {Array.from({ length: 8 }).map((_, i) => (
        <mesh key={i} ref={(el) => { sparks.current[i] = el; }} material={mats.coralHot}>
          <sphereGeometry args={[0.075, 14, 14]} />
        </mesh>
      ))}
    </group>
  );
}

/* ---------- Vertical Glass Connector Beam (Section 02 -> Section 03) ---------- */

function ConnectorBeamTop({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const collar = useMemo(() => chamferedRing(0.22, 0.31, 0.16, 0.025, 48), []);
  useEffect(() => () => collar.dispose(), [collar]);

  useFrame(() => {
    if (root.current) root.current.visible = clockRef.current > 0.65 && clockRef.current < 2.65;
  });

  const length = Math.abs(Y_SECURITY - Y_PROVIDERS) - 2.7;
  const midY = (Y_PROVIDERS + Y_SECURITY) / 2;
  return (
    <group ref={root} position={[-0.55, midY, 0]}>
      <mesh material={mats.pipeGlass}>
        <cylinderGeometry args={[0.22, 0.22, length, 32, 1, true]} />
      </mesh>
      <mesh material={mats.whiteBeam}>
        <cylinderGeometry args={[0.045, 0.045, length, 16]} />
      </mesh>
      <mesh position={[0, length * 0.28, 0]} geometry={collar} material={mats.titanium} />
      <mesh position={[0, -length * 0.28, 0]} geometry={collar} material={mats.titanium} />
    </group>
  );
}

/* ---------- SECTION 03: Security at Every Request ---------- */

function SecurityVault({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const upperRing = useRef<Mesh>(null);
  const lowerRing = useRef<Mesh>(null);
  const lockGroup = useRef<Group>(null);
  const orbitGroup = useRef<Group>(null);

  const geos = useMemo(
    () => ({
      discTop: chamferedDisc(1.24, 0.052, 0.014, 64),
      discMid: chamferedDisc(1.38, 0.052, 0.014, 64),
      discBase: chamferedDisc(2.26, 0.044, 0.012, 80),
      pedestal: chamferedDisc(1.32, 0.34, 0.045, 64),
    }),
    [],
  );
  useEffect(
    () => () => {
      Object.values(geos).forEach((g) => g.dispose());
    },
    [geos],
  );

  useFrame((state) => {
    const c = clockRef.current;
    if (root.current) {
      root.current.visible = c > 1.2 && c < 3.35;
      if (!root.current.visible) return;
    }
    const time = state.clock.elapsedTime;
    if (upperRing.current) {
      upperRing.current.position.y = 0.92 + Math.sin(time * 2.1) * 0.16;
      upperRing.current.scale.setScalar(1 + Math.sin(time * 2.1) * 0.05);
    }
    if (lowerRing.current) {
      lowerRing.current.position.y = -0.82 - Math.sin(time * 2.1) * 0.14;
    }
    if (lockGroup.current) {
      lockGroup.current.rotation.y = Math.sin(time * 0.65) * 0.28;
    }
    if (orbitGroup.current) {
      orbitGroup.current.rotation.y = time * 0.45;
    }
  });

  return (
    <group ref={root} position={[0.35, Y_SECURITY, 0]}>
      {/* Center Stacked Glass Disc Scanner */}
      <group position={[-0.9, 0, 0]}>
        <mesh position={[0, -1.78, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
          <planeGeometry args={[5.0, 5.0]} />
        </mesh>

        <mesh position={[0, 1.55, 0]} geometry={geos.discTop} material={mats.clearGlass} />
        <mesh position={[0, 0.96, 0]} geometry={geos.discMid} material={mats.clearGlass} />

        {/* Glowing Coral Scanning Rings */}
        <mesh ref={upperRing} rotation={[Math.PI / 2, 0, 0]} position={[0, 0.96, 0]} material={mats.coralHot}>
          <torusGeometry args={[0.92, 0.026, 12, 80]} />
        </mesh>
        <mesh ref={lowerRing} rotation={[Math.PI / 2, 0, 0]} position={[0, -0.82, 0]} material={mats.coral}>
          <torusGeometry args={[0.96, 0.022, 12, 80]} />
        </mesh>

        {/* Center 3D Padlock inside upright machined octagonal frame */}
        <group ref={lockGroup} position={[0, 0.05, 0]}>
          <mesh rotation={[0, 0, Math.PI / 8]} material={mats.graphite}>
            <torusGeometry args={[0.76, 0.095, 10, 8]} />
          </mesh>
          <mesh rotation={[0, 0, Math.PI / 8]} material={mats.titanium}>
            <torusGeometry args={[0.66, 0.015, 8, 8]} />
          </mesh>
          <mesh rotation={[Math.PI / 2, 0, 0]} material={mats.smokedGlass}>
            <cylinderGeometry args={[0.65, 0.65, 0.1, 8]} />
          </mesh>
          <PadlockMesh mats={mats} scale={1.18} />
        </group>

        <mesh position={[0, -0.85, 0]} geometry={geos.discMid} material={mats.clearGlass} />

        {/* Machined dark metallic circular pedestal + coral trim */}
        <mesh position={[0, -1.45, 0]} geometry={geos.pedestal} material={mats.graphite} />
        <mesh position={[0, -1.6, 0]} rotation={[Math.PI / 2, 0, 0]} material={mats.coral}>
          <torusGeometry args={[1.32, 0.02, 10, 80]} />
        </mesh>

        {/* Wide outer transparent base halo disc + orbiting titanium beads */}
        <mesh position={[0, -1.68, 0]} geometry={geos.discBase} material={mats.clearGlass} />
        <group ref={orbitGroup} position={[0, -1.62, 0]}>
          {[0, 2.1, 4.2].map((angle) => (
            <mesh key={angle} position={[Math.cos(angle) * 2.15, 0.06, Math.sin(angle) * 2.15]} material={mats.titanium}>
              <sphereGeometry args={[0.072, 16, 16]} />
            </mesh>
          ))}
        </group>
      </group>

      {/* Right Companion Glass Vault Cabinet */}
      <group position={[3.05, -0.05, 0.15]} rotation={[0, -0.35, 0]}>
        <mesh position={[0, -1.52, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
          <planeGeometry args={[3.4, 2.4]} />
        </mesh>
        <RoundedBox args={[1.82, 0.28, 0.96]} radius={0.09} smoothness={4} position={[0, 1.35, 0]} material={mats.graphite} />
        <RoundedBox args={[1.7, 2.38, 0.86]} radius={0.08} smoothness={4} position={[0, 0.02, 0]} material={mats.clearGlass} />
        <RoundedBox args={[1.82, 0.34, 0.96]} radius={0.09} smoothness={4} position={[0, -1.28, 0]} material={mats.graphiteMatte} />
        <RoundedBox args={[1.84, 0.036, 0.98]} radius={0.018} smoothness={2} position={[0, -1.22, 0]} material={mats.coral} />

        {/* Inner dark metallic shield + forward-mounted lock */}
        <RoundedBox args={[0.98, 1.18, 0.18]} radius={0.18} smoothness={4} position={[0, 0.04, -0.06]} material={mats.graphite} />
        <RoundedBox args={[0.84, 1.04, 0.19]} radius={0.14} smoothness={4} position={[0, 0.04, -0.06]} material={mats.titanium} />
        <group position={[0, 0.02, 0.14]}>
          <PadlockMesh mats={mats} scale={0.95} />
        </group>
      </group>

      {/* Subtle floating smoked-glass accent cubes */}
      <RoundedBox args={[0.42, 0.42, 0.42]} radius={0.06} position={[-1.8, 1.65, 0.4]} rotation={[0.4, 0.6, 0.2]} material={mats.smokedGlass} />
      <RoundedBox args={[0.36, 0.36, 0.36]} radius={0.06} position={[4.15, -1.55, 0.5]} rotation={[0.5, 0.2, 0.4]} material={mats.smokedGlass} />
    </group>
  );
}

/* ---------- SECTION 04: 3-Way Glass Pipe Manifold & Model Terminals ---------- */

function RoutingManifold({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const pulseLeft = useRef<Mesh>(null);
  const pulseCenter = useRef<Mesh>(null);
  const pulseRight = useRef<Mesh>(null);

  const ringMats = useMemo(() => [createCoralChannel(1.2), createCoralChannel(1.2), createCoralChannel(1.2)], []);
  const collar = useMemo(() => chamferedRing(0.24, 0.33, 0.22, 0.03, 48), []);

  const { leftCurve, centerCurve, rightCurve, glassTubes, coralTubes, whiskerGeos } = useMemo(() => {
    const left = new CatmullRomCurve3([
      new Vector3(0, 3.6, 0),
      new Vector3(0, 1.5, 0),
      new Vector3(-0.35, 0.65, 0),
      new Vector3(-1.85, 0.55, 0),
      new Vector3(-2.35, 0.05, 0),
      new Vector3(-2.35, -1.45, 0),
    ]);
    const center = new CatmullRomCurve3([
      new Vector3(0, 3.6, 0),
      new Vector3(0, 0.6, 0),
      new Vector3(0, -1.45, 0),
    ]);
    const right = new CatmullRomCurve3([
      new Vector3(0, 3.6, 0),
      new Vector3(0, 1.5, 0),
      new Vector3(0.35, 0.65, 0),
      new Vector3(1.85, 0.55, 0),
      new Vector3(2.35, 0.05, 0),
      new Vector3(2.35, -1.45, 0),
    ]);
    const whiskers = [
      new CatmullRomCurve3([new Vector3(-0.15, 1.4, 0), new Vector3(-1.4, 1.25, 0.2), new Vector3(-2.85, 1.85, 0.1)]),
      new CatmullRomCurve3([new Vector3(-0.15, 1.15, 0), new Vector3(-1.5, 0.95, 0.25), new Vector3(-3.1, 1.25, 0.2)]),
      new CatmullRomCurve3([new Vector3(0.15, 1.35, 0), new Vector3(1.35, 1.15, 0.2), new Vector3(2.75, 1.8, 0.1)]),
    ];
    return {
      leftCurve: left,
      centerCurve: center,
      rightCurve: right,
      glassTubes: [left, center, right].map((c) => new TubeGeometry(c, 64, 0.25, 24, false)),
      coralTubes: [left, center, right].map((c) => new TubeGeometry(c, 64, 0.075, 14, false)),
      whiskerGeos: whiskers.map((c) => new TubeGeometry(c, 32, 0.014, 6, false)),
    };
  }, []);

  useEffect(
    () => () => {
      collar.dispose();
      ringMats.forEach((m) => m.dispose());
      [...glassTubes, ...coralTubes, ...whiskerGeos].forEach((g) => g.dispose());
    },
    [collar, ringMats, glassTubes, coralTubes, whiskerGeos],
  );

  useFrame((state) => {
    const c = clockRef.current;
    if (root.current) {
      root.current.visible = c > 2.2;
      if (!root.current.visible) return;
    }
    const time = state.clock.elapsedTime;
    const uL = (time * 0.42) % 1;
    const uC = (time * 0.42 + 0.33) % 1;
    const uR = (time * 0.42 + 0.66) % 1;
    pulseLeft.current?.position.copy(leftCurve.getPointAt(uL));
    pulseCenter.current?.position.copy(centerCurve.getPointAt(uC));
    pulseRight.current?.position.copy(rightCurve.getPointAt(uR));
    [uL, uC, uR].forEach((phase, idx) => {
      setCoral(ringMats[idx], 1.1 + smooth(0.68, 1.0, phase) * 5.2);
    });
  });

  const terminals = [-2.35, 0, 2.35];

  return (
    <group ref={root} position={[-0.78, Y_ROUTING, 0]} scale={0.92}>
      {/* Vertical entry pipe upward toward Section 03 */}
      <mesh position={[0, 6.9, 0]} material={mats.pipeGlass}>
        <cylinderGeometry args={[0.25, 0.25, 6.8, 28, 1, true]} />
      </mesh>
      <mesh position={[0, 6.9, 0]} material={mats.coralPlasma}>
        <cylinderGeometry args={[0.07, 0.07, 6.8, 14]} />
      </mesh>

      {/* Machined clamp collars */}
      <mesh position={[0, 2.05, 0]} geometry={collar} material={mats.graphite} />
      <mesh position={[-1.05, 0.56, 0]} rotation={[0, 0, Math.PI / 2]} geometry={collar} material={mats.graphite} />
      <mesh position={[1.05, 0.56, 0]} rotation={[0, 0, Math.PI / 2]} geometry={collar} material={mats.graphite} />
      <mesh position={[0, -0.45, 0]} geometry={collar} material={mats.graphite} />

      {/* Central glass diamond splitter */}
      <mesh position={[0, 0.52, 0]} rotation={[0, 0, Math.PI / 4]} material={mats.clearGlass}>
        <boxGeometry args={[0.74, 0.74, 0.45]} />
      </mesh>

      {/* 3 Curved Translucent Glass Tubes + Coral Liquid-Light Cores */}
      {glassTubes.map((geo, idx) => (
        <group key={idx}>
          <mesh geometry={geo} material={mats.pipeGlass} />
          <mesh geometry={coralTubes[idx]} material={mats.coralPlasma} />
        </group>
      ))}

      {/* Delicate arcing coral signal whiskers */}
      {whiskerGeos.map((geo, idx) => (
        <mesh key={`w-${idx}`} geometry={geo} material={mats.coral} />
      ))}

      {/* Animated Coral Liquid-Light Packets */}
      <mesh ref={pulseLeft} material={mats.coralHot}>
        <sphereGeometry args={[0.125, 16, 16]} />
      </mesh>
      <mesh ref={pulseCenter} material={mats.coralHot}>
        <sphereGeometry args={[0.125, 16, 16]} />
      </mesh>
      <mesh ref={pulseRight} material={mats.coralHot}>
        <sphereGeometry args={[0.125, 16, 16]} />
      </mesh>

      {/* 3 Model Hardware Pedestals */}
      {terminals.map((tx, idx) => (
        <group key={tx} position={[tx, -1.75, 0]} rotation={[0.14, Math.PI / 4, 0]}>
          <mesh position={[0, -0.26, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
            <planeGeometry args={[2.1, 2.1]} />
          </mesh>
          <RoundedBox args={[1.18, 0.4, 1.18]} radius={0.12} smoothness={4} material={mats.graphite} />
          <RoundedBox args={[1.2, 0.03, 1.2]} radius={0.015} smoothness={2} position={[0, 0.12, 0]} material={mats.titanium} />
          <mesh position={[0, 0.3, 0]} material={mats.clearGlass}>
            <cylinderGeometry args={[0.35, 0.39, 0.28, 28]} />
          </mesh>
          {/* Port sockets */}
          {[-0.2, 0.2].map((px) => (
            <mesh key={px} position={[px, -0.02, 0.595]} material={mats.led}>
              <boxGeometry args={[0.07, 0.035, 0.015]} />
            </mesh>
          ))}
          <mesh position={[0, -0.14, 0]} rotation={[Math.PI / 2, 0, 0]} material={ringMats[idx]}>
            <boxGeometry args={[1.22, 1.22, 0.045]} />
          </mesh>
        </group>
      ))}

      {/* Smoked glass accent cube on the left */}
      <RoundedBox args={[0.56, 0.56, 0.56]} radius={0.07} position={[-3.3, 1.1, 0.5]} rotation={[0.45, 0.6, 0.2]} material={mats.smokedGlass} />
    </group>
  );
}

/* ---------- SECTION 05: One API Square Microchip + Vertical Coral Laser ---------- */

function createChipGlowTexture() {
  if (typeof document === 'undefined') return null;
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  const c = size / 2;
  const g = ctx.createRadialGradient(c, c, 0, c, c, c);
  g.addColorStop(0.0, 'rgba(255, 250, 245, 1.0)');
  g.addColorStop(0.16, 'rgba(255, 198, 184, 0.96)');
  g.addColorStop(0.36, 'rgba(255, 107, 91, 0.78)');
  g.addColorStop(0.66, 'rgba(255, 107, 91, 0.22)');
  g.addColorStop(1.0, 'rgba(255, 107, 91, 0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  const tex = new CanvasTexture(canvas);
  tex.colorSpace = SRGBColorSpace;
  return tex;
}

function ApiMicrochip({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const glowMesh = useRef<Mesh>(null);
  const chipGroup = useRef<Group>(null);
  const laserMat = useMemo(() => createCoralChannel(3.4), []);
  const rimMat = useMemo(() => createCoralChannel(1.6), []);
  const glowTexture = useMemo(() => createChipGlowTexture(), []);
  const surfaceGlowMat = useMemo(
    () =>
      new MeshBasicMaterial({
        map: glowTexture ?? undefined,
        color: '#ffffff',
        transparent: true,
        opacity: 0.95,
        blending: AdditiveBlending,
        depthWrite: false,
        toneMapped: false,
      }),
    [glowTexture],
  );

  useEffect(
    () => () => {
      laserMat.dispose();
      rimMat.dispose();
      surfaceGlowMat.dispose();
      glowTexture?.dispose();
    },
    [laserMat, rimMat, surfaceGlowMat, glowTexture],
  );

  useFrame((state) => {
    const c = clockRef.current;
    if (root.current) {
      root.current.visible = c > 3.1;
      if (!root.current.visible) return;
    }
    const time = state.clock.elapsedTime;
    const pulse = 0.5 + 0.5 * Math.sin(time * 2.8);
    if (glowMesh.current) {
      glowMesh.current.scale.setScalar(0.94 + pulse * 0.1);
    }
    if (chipGroup.current) {
      chipGroup.current.position.y = Y_CHIP + Math.sin(time * 1.4) * 0.025;
    }
    surfaceGlowMat.opacity = 0.86 + pulse * 0.14;
    setCoral(laserMat, 2.8 + pulse * 1.6);
    setCoral(rimMat, 1.3 + pulse * 0.9);
  });

  return (
    <group ref={root} position={[0, 0, 0]}>
      {/* Sleek low-profile square Microchip centered directly above the Dashboard window */}
      <group ref={chipGroup} position={[0, Y_CHIP, 0]} rotation={[0.56, Math.PI / 4, 0]} scale={0.72}>
        <mesh position={[0, -0.22, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
          <planeGeometry args={[2.1, 2.1]} />
        </mesh>
        {/* Outer thin clear glass square frame */}
        <RoundedBox args={[1.56, 0.085, 1.56]} radius={0.036} smoothness={4} position={[0, -0.02, 0]} material={mats.clearGlass} />
        {/* Machined dark-graphite square die */}
        <RoundedBox args={[1.18, 0.15, 1.18]} radius={0.048} smoothness={4} position={[0, 0.03, 0]} material={mats.graphite} />
        {/* Thin titanium chamfered bevel collar */}
        <RoundedBox args={[1.21, 0.026, 1.21]} radius={0.012} smoothness={2} position={[0, -0.025, 0]} material={mats.titanium} />
        {/* Subtle coral under-seam */}
        <RoundedBox args={[1.2, 0.018, 1.2]} radius={0.008} smoothness={2} position={[0, -0.042, 0]} material={rimMat} />
        {/* Flush surface coral light hotspot (soft radial aura, no floating sphere) */}
        <mesh ref={glowMesh} position={[0, 0.109, 0]} rotation={[-Math.PI / 2, 0, 0]} material={surfaceGlowMat}>
          <planeGeometry args={[1.08, 1.08]} />
        </mesh>
      </group>

      {/* Crisp vertical coral laser beam dropping straight down into Dashboard top-center */}
      <mesh position={[0, Y_CHIP - 0.56, 0]} material={mats.coralPlasma}>
        <cylinderGeometry args={[0.058, 0.058, 1.08, 14]} />
      </mesh>
      <mesh position={[0, Y_CHIP - 0.56, 0]} material={laserMat}>
        <cylinderGeometry args={[0.015, 0.015, 1.08, 12]} />
      </mesh>
    </group>
  );
}

/* ---------- Leading Frame Sync (runs before Backdrop & section assemblies) ---------- */

function ClockSync({
  layout,
  scrollTargetRef,
  scrollOffsetRef,
  pointerRef,
  clockRef,
}: {
  layout: MutableRefObject<StoryLayout>;
  scrollTargetRef: MutableRefObject<number>;
  scrollOffsetRef: MutableRefObject<number>;
  pointerRef: MutableRefObject<{ x: number; y: number }>;
  clockRef: MutableRefObject<number>;
}) {
  const camPos = useMemo(() => new Vector3(), []);
  const lookPos = useMemo(() => new Vector3(), []);

  useFrame((state, delta) => {
    const nextOffset = MathUtils.damp(scrollOffsetRef.current, scrollTargetRef.current, 12, Math.min(delta, 0.1));
    scrollOffsetRef.current = nextOffset;

    const t = storyClock(nextOffset, layout.current.stops);
    clockRef.current = t;

    const isCompact = state.size.width < 820;
    sampleKeys(CAMERA_KEYS, t, camPos);
    sampleKeys(LOOK_KEYS, t, lookPos);

    if (isCompact) {
      const heroBlend = 1 - smooth(0.3, 1.0, t);
      const chipBlend = smooth(3.4, 4.0, t);
      camPos.z *= 1 + 0.38 * heroBlend + 0.14 * (1 - heroBlend) * (1 - chipBlend) + 0.08 * chipBlend;
      camPos.y += 0.35 * heroBlend - 0.55 * chipBlend;
      lookPos.y -= 0.55 * chipBlend;
    }

    camPos.x += pointerRef.current.x * 0.26;
    camPos.y += pointerRef.current.y * 0.14;

    state.camera.position.copy(camPos);
    state.camera.lookAt(lookPos);
  });

  return null;
}

/* ---------- Main Scene ---------- */

export function Scene({
  layout,
  scrollTargetRef,
  scrollOffsetRef,
  pointerRef,
}: {
  layout: MutableRefObject<StoryLayout>;
  scrollTargetRef: MutableRefObject<number>;
  scrollOffsetRef: MutableRefObject<number>;
  pointerRef: MutableRefObject<{ x: number; y: number }>;
}) {
  const coreMats = useMaterials();
  const clockRef = useRef(0);
  const compact = useThree((state) => state.size.width < 820);

  return (
    <>
      <ClockSync
        layout={layout}
        scrollTargetRef={scrollTargetRef}
        scrollOffsetRef={scrollOffsetRef}
        pointerRef={pointerRef}
        clockRef={clockRef}
      />
      <Backdrop layout={layout} clockRef={clockRef} scrollOffsetRef={scrollOffsetRef} reduced={false} />
      <StudioLights />
      <StudioEffects compact={compact} />
      <InferFlowCore mats={coreMats} clockRef={clockRef} />
      <ProviderNetwork mats={coreMats} clockRef={clockRef} />
      <ConnectorBeamTop mats={coreMats} clockRef={clockRef} />
      <SecurityVault mats={coreMats} clockRef={clockRef} />
      <RoutingManifold mats={coreMats} clockRef={clockRef} />
      <ApiMicrochip mats={coreMats} clockRef={clockRef} />
    </>
  );
}
