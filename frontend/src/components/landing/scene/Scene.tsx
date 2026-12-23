'use client';

import { RoundedBox } from '@react-three/drei';
import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useMemo, useRef, type MutableRefObject } from 'react';
import {
  CatmullRomCurve3,
  Group,
  MathUtils,
  Mesh,
  TubeGeometry,
  Vector3,
} from 'three';
import { Backdrop } from './Backdrop';
import { InferFlowCore } from './InferFlowCore';
import { chamferedDisc, chamferedRing, createCoralChannel, setCoral, smooth, useMaterials, type Mats } from './materials';
import { StudioLights } from './Studio';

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

/* Vertical section anchors along one continuous 3D pipeline (X = 0 spine for Sections 02–05) */
const Y_HERO = 0;
const Y_PROVIDERS = -12.0;
const Y_SECURITY = -24.0;
const Y_ROUTING = -36.0;
const Y_CHIP = -41.48;

/* Camera crane descending smoothly through all 5 connected stages */
const CAMERA_KEYS = [
  new Vector3(0.0, Y_HERO + 0.2, 9.8),
  new Vector3(1.15, Y_PROVIDERS + 0.72, 10.6),
  new Vector3(-0.55, Y_SECURITY + 0.35, 10.2),
  new Vector3(0.68, Y_ROUTING + 0.16, 10.4),
  new Vector3(0.0, -42.82, 10.6),
];

const LOOK_KEYS = [
  new Vector3(0.0, Y_HERO, 0),
  new Vector3(1.15, Y_PROVIDERS - 0.12, 0),
  new Vector3(-0.55, Y_SECURITY - 0.05, 0),
  new Vector3(0.68, Y_ROUTING - 0.12, 0),
  new Vector3(0.0, -42.82, 0),
];

/* Shared machined padlock assembly */
function PadlockMesh({ mats, scale = 1 }: { mats: Mats; scale?: number }) {
  return (
    <group scale={scale}>
      <mesh position={[0, 0.24, 0]} material={mats.titanium}>
        <torusGeometry args={[0.19, 0.05, 16, 40, Math.PI]} />
      </mesh>
      <RoundedBox args={[0.56, 0.44, 0.18]} radius={0.07} smoothness={4} position={[0, -0.02, 0]} material={mats.graphite} />
      <RoundedBox args={[0.42, 0.32, 0.2]} radius={0.05} smoothness={3} position={[0, -0.02, 0]} material={mats.titanium} />
      <mesh position={[0, 0.02, 0.105]} material={mats.coral}>
        <cylinderGeometry args={[0.044, 0.044, 0.02, 20]} />
      </mesh>
      <mesh position={[0, -0.06, 0.105]} material={mats.coral}>
        <boxGeometry args={[0.038, 0.105, 0.02]} />
      </mesh>
    </group>
  );
}

/* ---------- Conduit 01 -> 02: Sweeping optical link from Hero Core into Provider Hub ---------- */

function HeroToProvidersConduit({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const pulse = useRef<Mesh>(null);
  const pulseAura = useRef<Mesh>(null);
  const aspect = useThree((s) => s.size.width / Math.max(1, s.size.height));
  const compact = useThree((s) => s.size.width < 820);
  const heroX = compact ? 0 : Math.min(2.55, 2.48 * aspect * 0.54);

  const { curve, glassGeo, coreGeo } = useMemo(() => {
    const c = new CatmullRomCurve3([
      new Vector3(heroX, -1.55, 0),
      new Vector3(heroX * 0.85, -4.4, 0),
      new Vector3(heroX * 0.25, -7.8, 0),
      new Vector3(0, Y_PROVIDERS + 0.38, 0),
    ]);
    return {
      curve: c,
      glassGeo: new TubeGeometry(c, 56, 0.11, 18, false),
      coreGeo: new TubeGeometry(c, 56, 0.018, 8, false),
    };
  }, [heroX]);

  useEffect(
    () => () => {
      glassGeo.dispose();
      coreGeo.dispose();
    },
    [glassGeo, coreGeo],
  );

  useFrame((state) => {
    const c = clockRef.current;
    if (root.current) {
      root.current.visible = c > 0.08 && c < 1.65;
      if (!root.current.visible) return;
    }
    const u = (state.clock.elapsedTime * 0.36) % 1;
    if (pulse.current && pulseAura.current) {
      curve.getPointAt(u, pulse.current.position);
      pulseAura.current.position.copy(pulse.current.position);
      pulseAura.current.lookAt(state.camera.position);
    }
  });

  return (
    <group ref={root}>
      <mesh geometry={glassGeo} material={mats.pipeGlass} />
      <mesh geometry={coreGeo} material={mats.coralFilament} />
      <mesh ref={pulse} material={mats.coralHot}>
        <sphereGeometry args={[0.052, 12, 12]} />
      </mesh>
      <mesh ref={pulseAura} material={mats.coralAura}>
        <planeGeometry args={[0.32, 0.32]} />
      </mesh>
    </group>
  );
}

/* ---------- SECTION 02: Provider Connection Isometric Network (Centered on X = 0) ---------- */

const PROVIDER_NODES = [
  { pos: new Vector3(-2.35, 1.28, -1.15), entry: new Vector3(-4.2, 2.2, -1.8), hasCap: false },
  { pos: new Vector3(2.15, 1.32, -1.2), entry: new Vector3(3.9, 2.22, -1.85), hasCap: true },
  { pos: new Vector3(-2.45, -1.32, 1.15), entry: new Vector3(-4.3, -2.25, 1.9), hasCap: true },
  { pos: new Vector3(2.25, -1.28, 1.05), entry: new Vector3(3.95, -2.18, 1.78), hasCap: false },
];

function ProviderNetwork({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const hubCore = useRef<Group>(null);
  const sparks = useRef<(Mesh | null)[]>([]);
  const sparkAuras = useRef<(Mesh | null)[]>([]);

  const { outerCurves, innerCurves, outerGlassGeo, outerCoreGeo, innerGlassGeo, innerCoreGeo, capDisc, hubCollar } =
    useMemo(() => {
      const oCurves = PROVIDER_NODES.map(
        (n) => new CatmullRomCurve3([n.entry, n.entry.clone().lerp(n.pos, 0.52), n.pos]),
      );
      const iCurves = PROVIDER_NODES.map((n) => {
        const mid = n.pos.clone().multiplyScalar(0.5);
        mid.y += n.pos.y > 0 ? -0.22 : 0.22;
        return new CatmullRomCurve3([n.pos, mid, new Vector3(0, 0, 0)]);
      });
      return {
        outerCurves: oCurves,
        innerCurves: iCurves,
        outerGlassGeo: oCurves.map((c) => new TubeGeometry(c, 28, 0.044, 12, false)),
        outerCoreGeo: oCurves.map((c) => new TubeGeometry(c, 28, 0.011, 8, false)),
        innerGlassGeo: iCurves.map((c) => new TubeGeometry(c, 36, 0.056, 14, false)),
        innerCoreGeo: iCurves.map((c) => new TubeGeometry(c, 36, 0.013, 8, false)),
        capDisc: chamferedDisc(0.39, 0.075, 0.015, 48),
        hubCollar: chamferedRing(0.18, 0.28, 0.14, 0.02, 48),
      };
    }, []);

  useEffect(
    () => () => {
      [...outerGlassGeo, ...outerCoreGeo, ...innerGlassGeo, ...innerCoreGeo, capDisc, hubCollar].forEach((g) =>
        g.dispose(),
      );
    },
    [outerGlassGeo, outerCoreGeo, innerGlassGeo, innerCoreGeo, capDisc, hubCollar],
  );

  useFrame((state, delta) => {
    const c = clockRef.current;
    if (root.current) {
      root.current.visible = c > 0.3 && c < 2.35;
      if (!root.current.visible) return;
    }
    const time = state.clock.elapsedTime;
    if (hubCore.current) {
      hubCore.current.rotation.y += delta * 0.6;
      hubCore.current.rotation.x = Math.sin(time * 0.8) * 0.2;
    }
    sparks.current.forEach((mesh, idx) => {
      if (!mesh) return;
      const lane = idx % 4;
      const isInner = idx >= 4;
      const curve = isInner ? innerCurves[lane] : outerCurves[lane];
      const u = (time * (isInner ? 0.48 : 0.4) + lane * 0.24 + (isInner ? 0.42 : 0)) % 1;
      curve.getPointAt(u, mesh.position);
      const s = 0.65 + Math.sin(u * Math.PI) * 0.45;
      mesh.scale.setScalar(s);
      const aura = sparkAuras.current[idx];
      if (aura) {
        aura.position.copy(mesh.position);
        aura.scale.setScalar(s);
        aura.lookAt(state.camera.position);
      }
    });
  });

  const cornerOffsets = useMemo(
    () => [
      [-0.44, 0.44, 0.44],
      [0.44, 0.44, 0.44],
      [-0.44, 0.44, -0.44],
      [0.44, 0.44, -0.44],
      [-0.44, -0.44, 0.44],
      [0.44, -0.44, 0.44],
      [-0.44, -0.44, -0.44],
      [0.44, -0.44, -0.44],
    ],
    [],
  );

  return (
    <group ref={root} position={[0, Y_PROVIDERS, 0]} scale={0.8}>
      {/* Central Gateway Hub */}
      <group position={[0, 0, 0]} rotation={[0.18, Math.PI / 4, 0]}>
        <mesh position={[0, -1.14, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
          <planeGeometry args={[3.4, 3.4]} />
        </mesh>
        <RoundedBox args={[1.66, 0.26, 1.66]} radius={0.1} smoothness={4} position={[0, -0.9, 0]} material={mats.graphite} />
        <RoundedBox args={[1.68, 0.032, 1.68]} radius={0.015} smoothness={2} position={[0, -0.77, 0]} material={mats.titanium} />
        <RoundedBox args={[1.7, 0.028, 1.7]} radius={0.014} smoothness={2} position={[0, -1.01, 0]} material={mats.coral} />
        {cornerOffsets.map(([cx, cy, cz], i) => (
          <RoundedBox key={i} args={[0.38, 0.38, 0.38]} radius={0.06} smoothness={3} position={[cx, cy, cz]} material={mats.graphite} />
        ))}
        {[
          [0.48, 0, 0.48],
          [-0.48, 0, 0.48],
          [0.48, 0, -0.48],
          [-0.48, 0, -0.48],
        ].map(([sx, sy, sz], i) => (
          <mesh key={`s-${i}`} position={[sx, sy, sz]} material={mats.titanium}>
            <cylinderGeometry args={[0.018, 0.018, 0.92, 12]} />
          </mesh>
        ))}

        {/* Illuminated Coral inner core + gyro rings */}
        <group ref={hubCore}>
          <mesh material={mats.coralHot}>
            <octahedronGeometry args={[0.3, 0]} />
          </mesh>
          <mesh material={mats.coral}>
            <torusGeometry args={[0.48, 0.018, 10, 64]} />
          </mesh>
          <mesh rotation={[Math.PI / 2, 0.4, 0]} material={mats.titanium}>
            <torusGeometry args={[0.43, 0.014, 10, 64]} />
          </mesh>
        </group>
      </group>

      {/* Top & bottom vertical intake/egress machined collars along X = 0 */}
      <mesh position={[0, 1.04, 0]} geometry={hubCollar} material={mats.titanium} />
      <mesh position={[0, -1.04, 0]} geometry={hubCollar} material={mats.titanium} />

      {/* 4 Isometric Provider Hardware Modules */}
      {PROVIDER_NODES.map((node, index) => (
        <group key={index} position={node.pos} rotation={[0.15, Math.PI / 4, 0]}>
          <mesh position={[0, -0.62, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
            <planeGeometry args={[2.4, 2.4]} />
          </mesh>
          <RoundedBox args={[1.38, 0.5, 1.38]} radius={0.09} smoothness={4} position={[0, -0.28, 0]} material={mats.graphite} />
          <RoundedBox args={[1.4, 0.032, 1.4]} radius={0.016} smoothness={2} position={[0, -0.04, 0]} material={mats.titanium} />
          {[-0.18, 0, 0.18].map((lx) => (
            <mesh key={lx} position={[lx, -0.32, 0.695]} material={mats.led}>
              <boxGeometry args={[0.045, 0.022, 0.014]} />
            </mesh>
          ))}
          <RoundedBox
            args={[1.16, node.hasCap ? 0.34 : 0.68, 1.16]}
            radius={0.1}
            smoothness={4}
            position={[0, node.hasCap ? 0.16 : 0.32, 0]}
            material={mats.frostedGlass}
          />
          {node.hasCap ? <mesh position={[0, 0.36, 0]} geometry={capDisc} material={mats.graphite} /> : null}
        </group>
      ))}

      {/* Subtle Optical Glass Conduits + Internal Coral Filaments */}
      {outerGlassGeo.map((geo, i) => (
        <group key={`o-${i}`}>
          <mesh geometry={geo} material={mats.pipeGlass} />
          <mesh geometry={outerCoreGeo[i]} material={mats.coralFilament} />
        </group>
      ))}
      {innerGlassGeo.map((geo, i) => (
        <group key={`i-${i}`}>
          <mesh geometry={geo} material={mats.pipeGlass} />
          <mesh geometry={innerCoreGeo[i]} material={mats.coralFilament} />
        </group>
      ))}

      {/* Subtle Optical Terminals at outer curve tips */}
      {PROVIDER_NODES.map((node, i) => (
        <mesh key={`term-${i}`} position={node.entry} material={mats.titanium}>
          <sphereGeometry args={[0.052, 12, 12]} />
        </mesh>
      ))}

      {/* Streaming Sparks with soft radial aura */}
      {Array.from({ length: 8 }).map((_, i) => (
        <group key={i}>
          <mesh ref={(el) => { sparks.current[i] = el; }} material={mats.coralHot}>
            <sphereGeometry args={[0.045, 12, 12]} />
          </mesh>
          <mesh ref={(el) => { sparkAuras.current[i] = el; }} material={mats.coralAura}>
            <planeGeometry args={[0.26, 0.26]} />
          </mesh>
        </group>
      ))}
    </group>
  );
}

/* ---------- Vertical Optical Connector (Section 02 -> Section 03 along X = 0) ---------- */

function ConnectorBeamTop({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const pulse = useRef<Mesh>(null);
  const pulseAura = useRef<Mesh>(null);
  const collar = useMemo(() => chamferedRing(0.18, 0.27, 0.14, 0.022, 48), []);
  useEffect(() => () => collar.dispose(), [collar]);

  const topY = Y_PROVIDERS - 0.83;
  const botY = Y_SECURITY + 1.44;
  const length = topY - botY;
  const midY = (topY + botY) / 2;

  useFrame((state) => {
    if (root.current) {
      root.current.visible = clockRef.current > 0.55 && clockRef.current < 2.65;
      if (!root.current.visible) return;
    }
    const u = (state.clock.elapsedTime * 0.42) % 1;
    const py = topY - u * length;
    if (pulse.current && pulseAura.current) {
      pulse.current.position.set(0, py, 0);
      pulseAura.current.position.set(0, py, 0);
      pulseAura.current.lookAt(state.camera.position);
    }
  });

  return (
    <group ref={root} position={[0, 0, 0]}>
      <mesh position={[0, midY, 0]} material={mats.pipeGlass}>
        <cylinderGeometry args={[0.18, 0.18, length, 28, 1, true]} />
      </mesh>
      <mesh position={[0, midY, 0]} material={mats.coralFilament}>
        <cylinderGeometry args={[0.024, 0.024, length, 14]} />
      </mesh>
      <mesh position={[0, topY - 0.06, 0]} geometry={collar} material={mats.titanium} />
      <mesh position={[0, botY + 0.05, 0]} geometry={collar} material={mats.titanium} />
      <mesh ref={pulse} material={mats.coralHot}>
        <sphereGeometry args={[0.058, 12, 12]} />
      </mesh>
      <mesh ref={pulseAura} material={mats.coralAura}>
        <planeGeometry args={[0.34, 0.34]} />
      </mesh>
    </group>
  );
}

/* ---------- SECTION 03: Security at Every Request (Centered on X = 0) ---------- */

function SecurityVault({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const upperRing = useRef<Mesh>(null);
  const lowerRing = useRef<Mesh>(null);
  const lockGroup = useRef<Group>(null);
  const orbitGroup = useRef<Group>(null);

  const geos = useMemo(
    () => ({
      discTop: chamferedDisc(1.22, 0.048, 0.014, 64),
      discMid: chamferedDisc(1.36, 0.048, 0.014, 64),
      discBase: chamferedDisc(2.14, 0.042, 0.012, 80),
      pedestal: chamferedDisc(1.28, 0.32, 0.042, 64),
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
      root.current.visible = c > 1.25 && c < 3.4;
      if (!root.current.visible) return;
    }
    const time = state.clock.elapsedTime;
    if (upperRing.current) {
      upperRing.current.position.y = 0.92 + Math.sin(time * 2.0) * 0.14;
      upperRing.current.scale.setScalar(1 + Math.sin(time * 2.0) * 0.04);
    }
    if (lowerRing.current) {
      lowerRing.current.position.y = -0.82 - Math.sin(time * 2.0) * 0.12;
    }
    if (lockGroup.current) {
      lockGroup.current.rotation.y = Math.sin(time * 0.65) * 0.25;
    }
    if (orbitGroup.current) {
      orbitGroup.current.rotation.y = time * 0.42;
    }
  });

  return (
    <group ref={root} position={[0, Y_SECURITY, 0]} scale={0.92}>
      {/* Center Stacked Glass Disc Scanner */}
      <group position={[0, 0, 0]}>
        <mesh position={[0, -1.78, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
          <planeGeometry args={[4.8, 4.8]} />
        </mesh>

        <mesh position={[0, 1.54, 0]} geometry={geos.discTop} material={mats.clearGlass} />
        <mesh position={[0, 0.96, 0]} geometry={geos.discMid} material={mats.clearGlass} />

        {/* Delicate Coral Scanning Rings */}
        <mesh ref={upperRing} rotation={[Math.PI / 2, 0, 0]} position={[0, 0.96, 0]} material={mats.coralHot}>
          <torusGeometry args={[0.92, 0.015, 10, 80]} />
        </mesh>
        <mesh ref={lowerRing} rotation={[Math.PI / 2, 0, 0]} position={[0, -0.82, 0]} material={mats.coral}>
          <torusGeometry args={[0.96, 0.014, 10, 80]} />
        </mesh>

        {/* Center 3D Padlock inside upright machined octagonal frame */}
        <group ref={lockGroup} position={[0, 0.05, 0]}>
          <mesh rotation={[0, 0, Math.PI / 8]} material={mats.graphite}>
            <torusGeometry args={[0.76, 0.088, 10, 8]} />
          </mesh>
          <mesh rotation={[0, 0, Math.PI / 8]} material={mats.titanium}>
            <torusGeometry args={[0.66, 0.015, 8, 8]} />
          </mesh>
          <mesh rotation={[Math.PI / 2, 0, 0]} material={mats.smokedGlass}>
            <cylinderGeometry args={[0.65, 0.65, 0.09, 8]} />
          </mesh>
          <PadlockMesh mats={mats} scale={1.15} />
        </group>

        <mesh position={[0, -0.85, 0]} geometry={geos.discMid} material={mats.clearGlass} />

        {/* Machined dark metallic circular pedestal + coral trim */}
        <mesh position={[0, -1.45, 0]} geometry={geos.pedestal} material={mats.graphite} />
        <mesh position={[0, -1.58, 0]} rotation={[Math.PI / 2, 0, 0]} material={mats.coral}>
          <torusGeometry args={[1.28, 0.016, 10, 80]} />
        </mesh>

        {/* Wide outer transparent base halo disc + orbiting titanium beads */}
        <mesh position={[0, -1.68, 0]} geometry={geos.discBase} material={mats.clearGlass} />
        <group ref={orbitGroup} position={[0, -1.62, 0]}>
          {[0, 2.1, 4.2].map((angle) => (
            <mesh key={angle} position={[Math.cos(angle) * 2.02, 0.06, Math.sin(angle) * 2.02]} material={mats.titanium}>
              <sphereGeometry args={[0.068, 14, 14]} />
            </mesh>
          ))}
        </group>
      </group>

      {/* Right Companion Glass Vault Cabinet */}
      <group position={[3.05, -0.05, 0.1]} rotation={[0, -0.32, 0]}>
        <mesh position={[0, -1.52, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
          <planeGeometry args={[3.2, 2.2]} />
        </mesh>
        <RoundedBox args={[1.76, 0.24, 0.92]} radius={0.08} smoothness={4} position={[0, 1.32, 0]} material={mats.graphite} />
        <RoundedBox args={[1.78, 0.028, 0.94]} radius={0.014} smoothness={2} position={[0, 1.2, 0]} material={mats.titanium} />
        <RoundedBox args={[1.66, 2.34, 0.84]} radius={0.08} smoothness={4} position={[0, 0.02, 0]} material={mats.clearGlass} />
        <RoundedBox args={[1.76, 0.3, 0.92]} radius={0.08} smoothness={4} position={[0, -1.26, 0]} material={mats.graphite} />
        <RoundedBox args={[1.78, 0.028, 0.94]} radius={0.014} smoothness={2} position={[0, -1.16, 0]} material={mats.coral} />

        {/* Inner brushed titanium shield + forward-mounted lock */}
        <RoundedBox args={[0.96, 1.16, 0.16]} radius={0.18} smoothness={4} position={[0, 0.04, -0.06]} material={mats.graphite} />
        <RoundedBox args={[0.82, 1.02, 0.17]} radius={0.14} smoothness={4} position={[0, 0.04, -0.06]} material={mats.titanium} />
        <group position={[0, 0.02, 0.12]}>
          <PadlockMesh mats={mats} scale={0.92} />
        </group>
      </group>
    </group>
  );
}

/* ---------- Vertical Optical Connector (Section 03 -> Section 04 along X = 0) ---------- */

function ConnectorBeamMid({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const pulse = useRef<Mesh>(null);
  const pulseAura = useRef<Mesh>(null);
  const collar = useMemo(() => chamferedRing(0.18, 0.27, 0.14, 0.022, 48), []);
  useEffect(() => () => collar.dispose(), [collar]);

  const topY = Y_SECURITY - 1.56;
  const botY = Y_ROUTING + 1.65;
  const length = topY - botY;
  const midY = (topY + botY) / 2;

  useFrame((state) => {
    if (root.current) {
      root.current.visible = clockRef.current > 1.75 && clockRef.current < 3.65;
      if (!root.current.visible) return;
    }
    const u = (state.clock.elapsedTime * 0.44 + 0.35) % 1;
    const py = topY - u * length;
    if (pulse.current && pulseAura.current) {
      pulse.current.position.set(0, py, 0);
      pulseAura.current.position.set(0, py, 0);
      pulseAura.current.lookAt(state.camera.position);
    }
  });

  return (
    <group ref={root} position={[0, 0, 0]}>
      <mesh position={[0, midY, 0]} material={mats.pipeGlass}>
        <cylinderGeometry args={[0.19, 0.19, length, 28, 1, true]} />
      </mesh>
      <mesh position={[0, midY, 0]} material={mats.coralFilament}>
        <cylinderGeometry args={[0.026, 0.026, length, 14]} />
      </mesh>
      <mesh position={[0, topY - 0.12, 0]} geometry={collar} material={mats.titanium} />
      <mesh ref={pulse} material={mats.coralHot}>
        <sphereGeometry args={[0.062, 12, 12]} />
      </mesh>
      <mesh ref={pulseAura} material={mats.coralAura}>
        <planeGeometry args={[0.36, 0.36]} />
      </mesh>
    </group>
  );
}

/* ---------- SECTION 04: 3-Way Glass Pipe Manifold & Model Terminals (Centered on X = 0) ---------- */

function RoutingManifold({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const pulseLeft = useRef<Mesh>(null);
  const pulseCenter = useRef<Mesh>(null);
  const pulseRight = useRef<Mesh>(null);
  const auraLeft = useRef<Mesh>(null);
  const auraCenter = useRef<Mesh>(null);
  const auraRight = useRef<Mesh>(null);

  const ringMats = useMemo(() => [createCoralChannel(1.0), createCoralChannel(1.0), createCoralChannel(1.0)], []);
  const collar = useMemo(() => chamferedRing(0.22, 0.31, 0.18, 0.026, 48), []);

  const { leftCurve, centerCurve, rightCurve, glassTubes, coralTubes, whiskerGeos } = useMemo(() => {
    const left = new CatmullRomCurve3([
      new Vector3(0, 2.25, 0),
      new Vector3(0, 1.3, 0),
      new Vector3(-0.35, 0.62, 0),
      new Vector3(-1.82, 0.52, 0),
      new Vector3(-2.3, 0.05, 0),
      new Vector3(-2.3, -1.45, 0),
    ]);
    const center = new CatmullRomCurve3([
      new Vector3(0, 2.25, 0),
      new Vector3(0, 0.6, 0),
      new Vector3(0, -1.45, 0),
    ]);
    const right = new CatmullRomCurve3([
      new Vector3(0, 2.25, 0),
      new Vector3(0, 1.3, 0),
      new Vector3(0.35, 0.62, 0),
      new Vector3(1.82, 0.52, 0),
      new Vector3(2.3, 0.05, 0),
      new Vector3(2.3, -1.45, 0),
    ]);
    const whiskers = [
      new CatmullRomCurve3([new Vector3(-0.15, 1.35, 0), new Vector3(-1.35, 1.2, 0.18), new Vector3(-2.65, 1.75, 0.1)]),
      new CatmullRomCurve3([new Vector3(0.15, 1.35, 0), new Vector3(1.35, 1.2, 0.18), new Vector3(2.65, 1.75, 0.1)]),
    ];
    return {
      leftCurve: left,
      centerCurve: center,
      rightCurve: right,
      glassTubes: [left, center, right].map((c) => new TubeGeometry(c, 56, 0.22, 20, false)),
      coralTubes: [left, center, right].map((c) => new TubeGeometry(c, 56, 0.032, 10, false)),
      whiskerGeos: whiskers.map((c) => new TubeGeometry(c, 28, 0.011, 6, false)),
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
      root.current.visible = c > 2.25;
      if (!root.current.visible) return;
    }
    const time = state.clock.elapsedTime;
    const uL = (time * 0.42) % 1;
    const uC = (time * 0.42 + 0.33) % 1;
    const uR = (time * 0.42 + 0.66) % 1;

    if (pulseLeft.current && auraLeft.current) {
      leftCurve.getPointAt(uL, pulseLeft.current.position);
      auraLeft.current.position.copy(pulseLeft.current.position);
      auraLeft.current.lookAt(state.camera.position);
    }
    if (pulseCenter.current && auraCenter.current) {
      centerCurve.getPointAt(uC, pulseCenter.current.position);
      auraCenter.current.position.copy(pulseCenter.current.position);
      auraCenter.current.lookAt(state.camera.position);
    }
    if (pulseRight.current && auraRight.current) {
      rightCurve.getPointAt(uR, pulseRight.current.position);
      auraRight.current.position.copy(pulseRight.current.position);
      auraRight.current.lookAt(state.camera.position);
    }
    [uL, uC, uR].forEach((phase, idx) => {
      setCoral(ringMats[idx], 0.9 + smooth(0.68, 1.0, phase) * 3.0);
    });
  });

  const terminals = [-2.3, 0, 2.3];

  return (
    <group ref={root} position={[0, Y_ROUTING, 0]} scale={0.8}>
      {/* Machined clamp collars */}
      <mesh position={[0, 1.9, 0]} geometry={collar} material={mats.titanium} />
      <mesh position={[-1.02, 0.52, 0]} rotation={[0, 0, Math.PI / 2]} geometry={collar} material={mats.graphite} />
      <mesh position={[1.02, 0.52, 0]} rotation={[0, 0, Math.PI / 2]} geometry={collar} material={mats.graphite} />
      <mesh position={[0, -0.45, 0]} geometry={collar} material={mats.graphite} />

      {/* Central glass diamond splitter */}
      <mesh position={[0, 0.5, 0]} rotation={[0, 0, Math.PI / 4]} material={mats.clearGlass}>
        <boxGeometry args={[0.7, 0.7, 0.42]} />
      </mesh>

      {/* 3 Curved Translucent Glass Tubes + Fine Coral Filaments */}
      {glassTubes.map((geo, idx) => (
        <group key={idx}>
          <mesh geometry={geo} material={mats.pipeGlass} />
          <mesh geometry={coralTubes[idx]} material={mats.coralFilament} />
        </group>
      ))}

      {/* Subtle signal whiskers */}
      {whiskerGeos.map((geo, idx) => (
        <mesh key={`w-${idx}`} geometry={geo} material={mats.coralDim} />
      ))}

      {/* Animated Coral Light Packets + radial auras */}
      <mesh ref={pulseLeft} material={mats.coralHot}>
        <sphereGeometry args={[0.075, 14, 14]} />
      </mesh>
      <mesh ref={auraLeft} material={mats.coralAura}>
        <planeGeometry args={[0.42, 0.42]} />
      </mesh>
      <mesh ref={pulseCenter} material={mats.coralHot}>
        <sphereGeometry args={[0.075, 14, 14]} />
      </mesh>
      <mesh ref={auraCenter} material={mats.coralAura}>
        <planeGeometry args={[0.42, 0.42]} />
      </mesh>
      <mesh ref={pulseRight} material={mats.coralHot}>
        <sphereGeometry args={[0.075, 14, 14]} />
      </mesh>
      <mesh ref={auraRight} material={mats.coralAura}>
        <planeGeometry args={[0.42, 0.42]} />
      </mesh>

      {/* 3 Model Hardware Pedestals */}
      {terminals.map((tx, idx) => (
        <group key={tx} position={[tx, -1.72, 0]} rotation={[0.14, Math.PI / 4, 0]}>
          <mesh position={[0, -0.26, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
            <planeGeometry args={[2.0, 2.0]} />
          </mesh>
          <RoundedBox args={[1.14, 0.38, 1.14]} radius={0.11} smoothness={4} material={mats.graphite} />
          <RoundedBox args={[1.16, 0.028, 1.16]} radius={0.014} smoothness={2} position={[0, 0.12, 0]} material={mats.titanium} />
          <mesh position={[0, 0.28, 0]} material={mats.clearGlass}>
            <cylinderGeometry args={[0.33, 0.37, 0.26, 28]} />
          </mesh>
          {[-0.18, 0.18].map((px) => (
            <mesh key={px} position={[px, -0.02, 0.575]} material={mats.led}>
              <boxGeometry args={[0.05, 0.022, 0.012]} />
            </mesh>
          ))}
          <mesh position={[0, -0.14, 0]} rotation={[Math.PI / 2, 0, 0]} material={ringMats[idx]}>
            <boxGeometry args={[1.17, 1.17, 0.032]} />
          </mesh>
        </group>
      ))}
    </group>
  );
}

/* ---------- SECTION 05: Conduit from Center Terminal -> Square Microchip -> Console Laser ---------- */

function ApiMicrochip({ mats, clockRef }: { mats: Mats; clockRef: MutableRefObject<number> }) {
  const root = useRef<Group>(null);
  const glowMesh = useRef<Mesh>(null);
  const chipGroup = useRef<Group>(null);
  const feedPulse = useRef<Mesh>(null);
  const laserMat = useMemo(() => createCoralChannel(1.6), []);
  const rimMat = useMemo(() => createCoralChannel(1.2), []);

  useEffect(
    () => () => {
      laserMat.dispose();
      rimMat.dispose();
    },
    [laserMat, rimMat],
  );

  // Upper conduit bridges RoutingManifold center pedestal (-37.6) down toward One API header (-39.85)
  // so scrolling between 04 and 05 visibly connects them without crossing the "One API." text.
  const upperTop = Y_ROUTING - 1.52;
  const upperBot = Y_CHIP + 2.0;
  const upperLen = upperTop - upperBot;
  const upperMid = (upperTop + upperBot) / 2;

  useFrame((state) => {
    const c = clockRef.current;
    if (root.current) {
      root.current.visible = c > 3.1;
      if (!root.current.visible) return;
    }
    const time = state.clock.elapsedTime;
    const pulse = 0.5 + 0.5 * Math.sin(time * 2.6);
    if (glowMesh.current) {
      glowMesh.current.scale.setScalar(0.94 + pulse * 0.1);
    }
    if (chipGroup.current) {
      chipGroup.current.position.y = Y_CHIP + Math.sin(time * 1.4) * 0.022;
    }
    if (feedPulse.current) {
      const u = (time * 0.48) % 1;
      feedPulse.current.position.set(0, upperTop - u * upperLen, 0);
    }
    setCoral(laserMat, 1.4 + pulse * 1.2);
    setCoral(rimMat, 1.0 + pulse * 0.8);
  });

  return (
    <group ref={root} position={[0, 0, 0]}>
      {/* Upper optical feed bridging from Section 04 center pedestal down toward Section 05 */}
      <mesh position={[0, upperMid, 0]} material={mats.pipeGlass}>
        <cylinderGeometry args={[0.11, 0.11, upperLen, 20, 1, true]} />
      </mesh>
      <mesh position={[0, upperMid, 0]} material={mats.coralFilament}>
        <cylinderGeometry args={[0.022, 0.022, upperLen, 12]} />
      </mesh>
      <mesh ref={feedPulse} material={mats.coralHot}>
        <sphereGeometry args={[0.048, 12, 12]} />
      </mesh>

      {/* Sleek low-profile square Microchip centered inside the clearance band above Dashboard */}
      <group ref={chipGroup} position={[0, Y_CHIP, 0]} rotation={[0.56, Math.PI / 4, 0]} scale={0.66}>
        <mesh position={[0, -0.22, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={-1}>
          <planeGeometry args={[2.0, 2.0]} />
        </mesh>
        <RoundedBox args={[1.54, 0.082, 1.54]} radius={0.036} smoothness={4} position={[0, -0.02, 0]} material={mats.clearGlass} />
        <RoundedBox args={[1.16, 0.145, 1.16]} radius={0.048} smoothness={4} position={[0, 0.03, 0]} material={mats.graphite} />
        <RoundedBox args={[1.19, 0.026, 1.19]} radius={0.012} smoothness={2} position={[0, -0.024, 0]} material={mats.titanium} />
        <RoundedBox args={[1.18, 0.018, 1.18]} radius={0.008} smoothness={2} position={[0, -0.04, 0]} material={rimMat} />
        <mesh ref={glowMesh} position={[0, 0.106, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.coralAura}>
          <planeGeometry args={[1.1, 1.1]} />
        </mesh>
      </group>

      {/* Crisp vertical coral laser dropping directly into the Dashboard Console top-center */}
      <mesh position={[0, Y_CHIP - 0.44, 0]} material={mats.coralPlasma}>
        <cylinderGeometry args={[0.046, 0.046, 0.84, 14]} />
      </mesh>
      <mesh position={[0, Y_CHIP - 0.44, 0]} material={laserMat}>
        <cylinderGeometry args={[0.014, 0.014, 0.84, 12]} />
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
  onFirstFrame,
}: {
  layout: MutableRefObject<StoryLayout>;
  scrollTargetRef: MutableRefObject<number>;
  scrollOffsetRef: MutableRefObject<number>;
  pointerRef: MutableRefObject<{ x: number; y: number }>;
  clockRef: MutableRefObject<number>;
  onFirstFrame: () => void;
}) {
  const camPos = useMemo(() => new Vector3(), []);
  const lookPos = useMemo(() => new Vector3(), []);
  const notifiedRef = useRef(false);

  useFrame((state, delta) => {
    const nextOffset = MathUtils.damp(scrollOffsetRef.current, scrollTargetRef.current, 18, Math.min(delta, 0.05));
    scrollOffsetRef.current = nextOffset;

    const t = storyClock(nextOffset, layout.current.stops);
    clockRef.current = t;

    const isCompact = state.size.width < 820;
    sampleKeys(CAMERA_KEYS, t, camPos);
    sampleKeys(LOOK_KEYS, t, lookPos);

    if (isCompact) {
      const heroBlend = 1 - smooth(0.3, 1.0, t);
      const chipBlend = smooth(3.4, 4.0, t);
      camPos.z *= 1 + 0.36 * heroBlend + 0.14 * (1 - heroBlend) * (1 - chipBlend) + 0.08 * chipBlend;
      camPos.y += 0.35 * heroBlend - 0.55 * chipBlend;
      lookPos.y -= 0.55 * chipBlend;
    }

    camPos.x += pointerRef.current.x * 0.22;
    camPos.y += pointerRef.current.y * 0.12;

    state.camera.position.copy(camPos);
    state.camera.lookAt(lookPos);

    if (!notifiedRef.current) {
      notifiedRef.current = true;
      onFirstFrame();
    }
  });

  return null;
}

/* ---------- Main Scene ---------- */

export function Scene({
  layout,
  scrollTargetRef,
  scrollOffsetRef,
  pointerRef,
  onFirstFrame,
}: {
  layout: MutableRefObject<StoryLayout>;
  scrollTargetRef: MutableRefObject<number>;
  scrollOffsetRef: MutableRefObject<number>;
  pointerRef: MutableRefObject<{ x: number; y: number }>;
  onFirstFrame: () => void;
}) {
  const coreMats = useMaterials();
  const clockRef = useRef(0);

  return (
    <>
      <ClockSync
        layout={layout}
        scrollTargetRef={scrollTargetRef}
        scrollOffsetRef={scrollOffsetRef}
        pointerRef={pointerRef}
        clockRef={clockRef}
        onFirstFrame={onFirstFrame}
      />
      <Backdrop layout={layout} clockRef={clockRef} scrollOffsetRef={scrollOffsetRef} reduced={false} />
      <StudioLights />
      <InferFlowCore mats={coreMats} clockRef={clockRef} />
      <HeroToProvidersConduit mats={coreMats} clockRef={clockRef} />
      <ProviderNetwork mats={coreMats} clockRef={clockRef} />
      <ConnectorBeamTop mats={coreMats} clockRef={clockRef} />
      <SecurityVault mats={coreMats} clockRef={clockRef} />
      <ConnectorBeamMid mats={coreMats} clockRef={clockRef} />
      <RoutingManifold mats={coreMats} clockRef={clockRef} />
      <ApiMicrochip mats={coreMats} clockRef={clockRef} />
    </>
  );
}
