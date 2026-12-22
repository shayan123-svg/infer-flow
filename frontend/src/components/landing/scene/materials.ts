'use client';

import { useEffect, useMemo } from 'react';
import {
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

/** HDR colour (values above 1 feed the bloom pass; tone mapping keeps the hue). */
export const hdr = (hex: string, k: number) => new Color(hex).multiplyScalar(k);

export const clamp01 = (v: number) => Math.min(1, Math.max(0, v));
export const smooth = (from: number, to: number, value: number) => {
  const x = clamp01((value - from) / (to - from));
  return x * x * (3 - 2 * x);
};

/**
 * Lathe profile helpers: precisely chamfered machined parts.
 * Points are (radius, height) pairs, revolved around the Y axis.
 */
export function lathe(points: [number, number][], segments = 96) {
  return new LatheGeometry(
    points.map(([r, y]) => new Vector2(r, y)),
    segments,
  );
}

/** Solid disc with chamfered top and bottom edges, centred on y = 0. */
export function chamferedDisc(radius: number, height: number, chamfer: number, segments = 96) {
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
export function chamferedRing(inner: number, outer: number, height: number, chamfer: number, segments = 96) {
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
  g.addColorStop(0, 'rgba(4,7,14,0.62)');
  g.addColorStop(0.35, 'rgba(4,7,14,0.34)');
  g.addColorStop(0.7, 'rgba(4,7,14,0.08)');
  g.addColorStop(1, 'rgba(4,7,14,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  return texture;
}

export function createMaterials() {
  return {
    /** Dark anodised aluminium housing. */
    graphite: new MeshPhysicalMaterial({
      color: '#2b303a',
      metalness: 0.92,
      roughness: 0.36,
      clearcoat: 0.35,
      clearcoatRoughness: 0.32,
    }),
    /** Bead-blasted graphite for bases and chassis. */
    graphiteMatte: new MeshPhysicalMaterial({ color: '#1d2129', metalness: 0.78, roughness: 0.52 }),
    /** Brushed titanium for spines, bezels, pins. */
    titanium: new MeshPhysicalMaterial({
      color: '#c3c8cf',
      metalness: 1,
      roughness: 0.27,
      anisotropy: 0.65,
    }),
    /** Deep port recesses. */
    recess: new MeshStandardMaterial({ color: '#06080c', metalness: 0.2, roughness: 0.75 }),
    /** Smoked transmission glass (InferFlow Core sleeve). */
    smokedGlass: new MeshPhysicalMaterial({
      color: '#ffffff',
      metalness: 0,
      roughness: 0.12,
      transmission: 1,
      thickness: 0.32,
      ior: 1.5,
      attenuationColor: new Color('#5f6b7f'),
      attenuationDistance: 0.85,
      clearcoat: 0.8,
      clearcoatRoughness: 0.08,
      specularIntensity: 1,
    }),
    /** Clear optical glass (tubes, discs, cabinets) — crisp physical reflections without redundant FBO passes. */
    clearGlass: new MeshPhysicalMaterial({
      color: '#dce6f4',
      metalness: 0.05,
      roughness: 0.08,
      ior: 1.48,
      reflectivity: 0.92,
      clearcoat: 1,
      clearcoatRoughness: 0.05,
      transparent: true,
      opacity: 0.34,
      depthWrite: false,
      side: DoubleSide,
    }),
    /** Frosted acid-etched glass (provider caps). */
    frostedGlass: new MeshPhysicalMaterial({
      color: '#d8e2ef',
      metalness: 0.04,
      roughness: 0.34,
      ior: 1.45,
      reflectivity: 0.75,
      clearcoat: 0.65,
      clearcoatRoughness: 0.24,
      transparent: true,
      opacity: 0.46,
      depthWrite: false,
    }),
    /** Thin transparent halo bands. */
    haloGlass: new MeshPhysicalMaterial({
      color: '#dde5f1',
      metalness: 0.3,
      roughness: 0.18,
      transparent: true,
      opacity: 0.16,
      depthWrite: false,
      side: DoubleSide,
    }),
    /** Hair-thin data connections. */
    hairline: new MeshBasicMaterial({ color: '#c8d3e6', transparent: true, opacity: 0.34, depthWrite: false }),
    hairlineDark: new MeshBasicMaterial({ color: '#2a3446', transparent: true, opacity: 0.32, depthWrite: false }),
    /** Optical glass pipe + coral plasma core. */
    pipeGlass: new MeshPhysicalMaterial({
      color: '#e8f0fa',
      metalness: 0.04,
      roughness: 0.08,
      clearcoat: 1,
      clearcoatRoughness: 0.05,
      ior: 1.48,
      transparent: true,
      opacity: 0.34,
      side: DoubleSide,
      depthWrite: false,
    }),
    coralPlasma: new MeshBasicMaterial({
      color: hdr(CORAL, 1.45),
      transparent: true,
      opacity: 0.42,
      toneMapped: false,
      depthWrite: false,
    }),
    whiteBeam: new MeshBasicMaterial({
      color: hdr('#fff4eb', 1.35),
      transparent: true,
      opacity: 0.65,
      toneMapped: false,
      depthWrite: false,
    }),
    /** HDR coral filaments: only thin details glow. */
    coral: new MeshBasicMaterial({ color: hdr(CORAL, 3.4), toneMapped: false }),
    coralHot: new MeshBasicMaterial({ color: hdr(CORAL, 8), toneMapped: false }),
    coralDim: new MeshBasicMaterial({ color: hdr(CORAL, 1.1), toneMapped: false }),
    led: new MeshBasicMaterial({ color: hdr('#eef3ff', 2.4), toneMapped: false }),
    shadow: new MeshBasicMaterial({
      map: shadowTexture(),
      transparent: true,
      depthWrite: false,
      toneMapped: false,
    }),
  };
}

export type Mats = ReturnType<typeof createMaterials>;

/** Animated coral filament whose intensity can be driven per frame. */
export function createCoralChannel(k = 2.2) {
  return new MeshBasicMaterial({ color: hdr(CORAL, k), toneMapped: false });
}

export function setCoral(material: MeshBasicMaterial, k: number) {
  material.color.set(CORAL).multiplyScalar(k);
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
