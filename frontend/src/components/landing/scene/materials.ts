'use client';

import { useEffect, useMemo } from 'react';
import {
  AdditiveBlending,
  CanvasTexture,
  Color,
  DoubleSide,
  LatheGeometry,
  MeshBasicMaterial,
  MeshPhysicalMaterial,
  MeshStandardMaterial,
  SRGBColorSpace,
  Vector2,
  type Material,
} from 'three';

export const CORAL = '#FF6B5B';

export const clamp01 = (v: number) => Math.min(1, Math.max(0, v));
export const smooth = (from: number, to: number, value: number) => {
  const x = clamp01((value - from) / (to - from));
  return x * x * (3 - 2 * x);
};

/**
 * Lathe profile helpers: precisely chamfered machined parts.
 * Points are (radius, height) pairs, revolved around the Y axis.
 */
export function lathe(points: [number, number][], segments = 84) {
  return new LatheGeometry(
    points.map(([r, y]) => new Vector2(r, y)),
    segments,
  );
}

/** Solid disc with chamfered top and bottom edges, centred on y = 0. */
export function chamferedDisc(radius: number, height: number, chamfer: number, segments = 84) {
  const h = height / 2;
  return lathe(
    [
      [0, -h],
      [radius - chamfer, -h],
      [radius, -h + chamfer],
      [radius, h - chamfer],
      [radius - chamfer, h],
      [0, h],
    ],
    segments,
  );
}

/** Solid machined ring (washer) with chamfered edges, centred on y = 0. */
export function chamferedRing(inner: number, outer: number, height: number, chamfer: number, segments = 84) {
  const h = height / 2;
  return lathe(
    [
      [inner, -h + chamfer],
      [inner + chamfer, -h],
      [outer - chamfer, -h],
      [outer, -h + chamfer],
      [outer, h - chamfer],
      [outer - chamfer, h],
      [inner + chamfer, h],
      [inner, h - chamfer],
      [inner, -h + chamfer],
    ],
    segments,
  );
}

function shadowTexture() {
  if (typeof document === 'undefined') return null;
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  g.addColorStop(0, 'rgba(4,7,14,0.54)');
  g.addColorStop(0.38, 'rgba(4,7,14,0.28)');
  g.addColorStop(0.72, 'rgba(4,7,14,0.06)');
  g.addColorStop(1, 'rgba(4,7,14,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  return texture;
}

export function createGlowTexture() {
  if (typeof document === 'undefined') return null;
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  const c = size / 2;
  const g = ctx.createRadialGradient(c, c, 0, c, c, c);
  g.addColorStop(0.0, 'rgba(255, 248, 242, 1.0)');
  g.addColorStop(0.18, 'rgba(255, 194, 174, 0.92)');
  g.addColorStop(0.42, 'rgba(255, 107, 91, 0.56)');
  g.addColorStop(0.72, 'rgba(255, 107, 91, 0.14)');
  g.addColorStop(1.0, 'rgba(255, 107, 91, 0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  const tex = new CanvasTexture(canvas);
  tex.colorSpace = SRGBColorSpace;
  return tex;
}

export function createMaterials() {
  const glowTex = createGlowTexture();
  return {
    /** Anodised slate-graphite housing with crisp chamfer highlights. */
    graphite: new MeshPhysicalMaterial({
      color: '#2d3646',
      metalness: 0.84,
      roughness: 0.34,
      clearcoat: 0.45,
      clearcoatRoughness: 0.24,
      envMapIntensity: 1.45,
    }),
    /** Bead-blasted dark slate for chassis bases (readable separation from navy bg). */
    graphiteMatte: new MeshPhysicalMaterial({
      color: '#1e2534',
      metalness: 0.68,
      roughness: 0.46,
      envMapIntensity: 1.2,
    }),
    /** Brushed titanium for bezels, rings, clamps, and spines. */
    titanium: new MeshPhysicalMaterial({
      color: '#cdd6e3',
      metalness: 0.95,
      roughness: 0.23,
      envMapIntensity: 1.35,
    }),
    /** Deep port recesses. */
    recess: new MeshStandardMaterial({ color: '#070b12', metalness: 0.2, roughness: 0.75 }),
    /** Smoked architectural optical glass (single-pass physical glass, zero FBO lag). */
    smokedGlass: new MeshPhysicalMaterial({
      color: '#34435a',
      metalness: 0.08,
      roughness: 0.11,
      ior: 1.5,
      reflectivity: 0.95,
      clearcoat: 1,
      clearcoatRoughness: 0.06,
      envMapIntensity: 1.5,
      transparent: true,
      opacity: 0.42,
      depthWrite: false,
    }),
    /** Clear optical glass (tubes, discs, cabinets). */
    clearGlass: new MeshPhysicalMaterial({
      color: '#dce6f5',
      metalness: 0.05,
      roughness: 0.08,
      ior: 1.48,
      reflectivity: 0.94,
      clearcoat: 1,
      clearcoatRoughness: 0.05,
      envMapIntensity: 1.35,
      transparent: true,
      opacity: 0.28,
      depthWrite: false,
      side: DoubleSide,
    }),
    /** Frosted acid-etched glass (provider caps). */
    frostedGlass: new MeshPhysicalMaterial({
      color: '#cfdbea',
      metalness: 0.05,
      roughness: 0.32,
      ior: 1.45,
      reflectivity: 0.78,
      clearcoat: 0.65,
      clearcoatRoughness: 0.22,
      envMapIntensity: 1.25,
      transparent: true,
      opacity: 0.44,
      depthWrite: false,
    }),
    /** Thin transparent halo bands. */
    haloGlass: new MeshPhysicalMaterial({
      color: '#dde5f1',
      metalness: 0.25,
      roughness: 0.18,
      transparent: true,
      opacity: 0.14,
      depthWrite: false,
      side: DoubleSide,
    }),
    /** Hair-thin data connections. */
    hairline: new MeshBasicMaterial({ color: '#c4d2e8', transparent: true, opacity: 0.28, depthWrite: false }),
    /** Optical glass pipe + refined warm coral inner filament. */
    pipeGlass: new MeshPhysicalMaterial({
      color: '#e5eef9',
      metalness: 0.05,
      roughness: 0.08,
      clearcoat: 1,
      clearcoatRoughness: 0.05,
      ior: 1.48,
      envMapIntensity: 1.35,
      transparent: true,
      opacity: 0.28,
      side: DoubleSide,
      depthWrite: false,
    }),
    coralPlasma: new MeshBasicMaterial({
      color: '#ff8a73',
      transparent: true,
      opacity: 0.42,
      depthWrite: false,
    }),
    coralFilament: new MeshBasicMaterial({
      color: '#ff9e85',
      transparent: true,
      opacity: 0.85,
      depthWrite: false,
    }),
    whiteBeam: new MeshBasicMaterial({
      color: '#f8f2ea',
      transparent: true,
      opacity: 0.48,
      depthWrite: false,
    }),
    /** Refined warm coral details (no harsh bloom blowouts). */
    coral: new MeshBasicMaterial({ color: CORAL, transparent: true, opacity: 0.94 }),
    coralHot: new MeshBasicMaterial({ color: '#ffc9b5', transparent: true, opacity: 0.98 }),
    coralDim: new MeshBasicMaterial({ color: '#d85b4c', transparent: true, opacity: 0.72 }),
    coralAura: new MeshBasicMaterial({
      map: glowTex ?? undefined,
      color: '#ffffff',
      transparent: true,
      opacity: 0.75,
      blending: AdditiveBlending,
      depthWrite: false,
    }),
    led: new MeshBasicMaterial({ color: '#c4d7f4', transparent: true, opacity: 0.78 }),
    shadow: new MeshBasicMaterial({
      map: shadowTexture(),
      transparent: true,
      depthWrite: false,
    }),
  };
}

export type Mats = ReturnType<typeof createMaterials>;

const _baseCoral = new Color(CORAL);
const _hotCoral = new Color('#ffd0be');

/** Animated coral filament whose luminance smoothly shifts between warm coral and bright peach. */
export function createCoralChannel(k = 1.0) {
  const m = new MeshBasicMaterial({ color: CORAL, transparent: true, opacity: 0.92 });
  setCoral(m, k);
  return m;
}

export function setCoral(material: MeshBasicMaterial, k: number) {
  const t = clamp01((k - 0.8) / 4.5);
  material.color.copy(_baseCoral).lerp(_hotCoral, t);
  material.opacity = 0.65 + 0.35 * clamp01(k / 2.2);
}

export function useMaterials() {
  const mats = useMemo(createMaterials, []);
  useEffect(
    () => () => {
      Object.values(mats).forEach((m: Material & { map?: { dispose: () => void } | null }) => {
        m.map?.dispose();
        m.dispose();
      });
    },
    [mats],
  );
  return mats;
}
