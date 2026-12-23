'use client';

import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useMemo, type MutableRefObject } from 'react';
import { Color, Fog, ShaderMaterial } from 'three';
import { smooth } from './materials';
import type { StoryLayout } from './Scene';

/**
 * Page gradient + lightweight rising atmospheric mist rendered inside the 3D scene.
 * Calibrated for NeutralToneMapping and fast single-pass fragment execution at 60/120fps.
 */

const STOPS: [number, string][] = [
  [0.0, '#0b1222'],
  [0.14, '#111c33'],
  [0.24, '#1c2c44'],
  [0.34, '#2e435d'],
  [0.44, '#4c6682'],
  [0.52, '#99a8b2'],
  [0.59, '#d2cdc2'],
  [0.67, '#e2dacd'],
  [0.77, '#eee7d9'],
  [1.0, '#f4ede0'],
];

const hexToVec = (hex: string) => {
  const c = new Color(hex);
  c.convertLinearToSRGB();
  return `vec3(${c.r.toFixed(4)}, ${c.g.toFixed(4)}, ${c.b.toFixed(4)})`;
};

const GRADIENT_GLSL = STOPS.slice(1)
  .map(([pos, hex], i) => {
    const [prevPos, prevHex] = STOPS[i];
    return `  if (y <= ${pos.toFixed(3)}) return mix(${hexToVec(prevHex)}, ${hexToVec(hex)}, smoothstep(${prevPos.toFixed(3)}, ${pos.toFixed(3)}, y));`;
  })
  .join('\n');

const vertexShader = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}
`;

const fragmentShader = /* glsl */ `
precision highp float;
varying vec2 vUv;
uniform float uTime;
uniform float uScroll;
uniform float uScrollPx;
uniform float uViewH;
uniform float uPageH;
uniform float uAspect;
uniform vec2 uSpot;
uniform float uSpotStrength;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123); }
float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}
float fbm2(vec2 p) {
  float v = 0.0;
  float a = 0.5;
  mat2 r = mat2(0.8, 0.6, -0.6, 0.8);
  for (int i = 0; i < 2; i++) {
    v += a * noise(p);
    p = r * p * 2.04 + vec2(1.7, 1.1);
    a *= 0.5;
  }
  return v;
}

vec3 gradient(float y) {
${GRADIENT_GLSL}
  return ${hexToVec(STOPS[STOPS.length - 1][1])};
}

vec3 srgbToLinear(vec3 c) {
  return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c));
}

void main() {
  vec2 uv = vUv;
  float pageY = clamp((uScrollPx + (1.0 - uv.y) * uViewH) / max(uPageH, 1.0), 0.0, 1.0);
  vec3 col = gradient(pageY);

  // Soft studio light pool behind the hero object.
  vec2 sd = (uv - uSpot) * vec2(uAspect, 1.0);
  col += vec3(0.055, 0.072, 0.105) * uSpotStrength * exp(-dot(sd, sd) * 2.2);

  // Gentle optical vignette only on the dark navy chapters (fades out cleanly before Section 04).
  vec2 vv = (uv - 0.5) * vec2(uAspect * 0.65, 1.0);
  col *= 1.0 - dot(vv, vv) * mix(0.16, 0.0, smoothstep(0.32, 0.54, pageY));

  // Lightweight atmospheric mist concentrated near lower horizon & final chapters.
  float boost = smoothstep(0.58, 0.96, uScroll);
  float bottomMask = smoothstep(0.76, 0.0, uv.y);
  if (bottomMask > 0.01 && (boost > 0.01 || pageY > 0.25)) {
    vec2 p = vec2(uv.x * uAspect, uv.y);
    float t = uTime;
    vec2 q = vec2(
      fbm2(p * 1.4 + vec2(0.03 * t, -0.14 * t)),
      fbm2(p * 1.6 + vec2(-0.025 * t, -0.18 * t) + vec2(4.2, 1.7))
    );
    float cloud = fbm2(p * 1.55 + q * 1.2 + vec2(0.01 * t, -0.15 * t));
    float plumes = smoothstep(0.28, 0.74, cloud);

    float leftMound = exp(-pow((uv.x - 0.14) / 0.26, 2.0)) * smoothstep(0.62, 0.04, uv.y);
    float rightMound = exp(-pow((uv.x - 0.90) / 0.24, 2.0)) * smoothstep(0.48, 0.02, uv.y);
    float bottomBank = pow(clamp(1.0 - uv.y * 1.6, 0.0, 1.0), 1.15);

    float bankShape = bottomBank * (0.24 + 0.76 * boost) + (leftMound * 0.75 + rightMound * 0.45) * boost;
    float density = clamp(bankShape * (0.45 + 0.65 * plumes), 0.0, 0.88);

    vec3 mistShadow = mix(vec3(0.28, 0.37, 0.5), vec3(0.74, 0.68, 0.6), smoothstep(0.22, 0.72, pageY));
    vec3 mistCrest = mix(vec3(0.84, 0.9, 0.96), vec3(1.0, 0.996, 0.984), smoothstep(0.18, 0.68, pageY));
    vec3 mist = mix(mistShadow, mistCrest, plumes);
    col = mix(col, mist, density);
  }

  // Subtle dither to eliminate banding.
  col += (hash(gl_FragCoord.xy) - 0.5) / 255.0;

  gl_FragColor = vec4(srgbToLinear(clamp(col, 0.0, 1.0)), 1.0);
}
`;

const STOP_COLORS = STOPS.map(([pos, hex]) => [pos, new Color(hex)] as const);
function gradientAt(y: number, out: Color) {
  for (let i = 1; i < STOP_COLORS.length; i += 1) {
    const [pos, color] = STOP_COLORS[i];
    if (y <= pos) {
      const [prevPos, prev] = STOP_COLORS[i - 1];
      return out.copy(prev).lerp(color, smooth(prevPos, pos, y));
    }
  }
  return out.copy(STOP_COLORS[STOP_COLORS.length - 1][1]);
}

export function Backdrop({
  layout,
  clockRef,
  scrollOffsetRef,
  reduced,
}: {
  layout: MutableRefObject<StoryLayout>;
  clockRef: MutableRefObject<number>;
  scrollOffsetRef: MutableRefObject<number>;
  reduced: boolean;
}) {
  const scene = useThree((s) => s.scene);
  const fogColor = useMemo(() => new Color(), []);

  const material = useMemo(
    () =>
      new ShaderMaterial({
        vertexShader,
        fragmentShader,
        depthTest: false,
        depthWrite: false,
        toneMapped: false,
        uniforms: {
          uTime: { value: 4.2 },
          uScroll: { value: 0 },
          uScrollPx: { value: 0 },
          uViewH: { value: 1 },
          uPageH: { value: 1 },
          uAspect: { value: 1 },
          uSpot: { value: [0.72, 0.5] },
          uSpotStrength: { value: 1 },
        },
      }),
    [],
  );

  useEffect(() => {
    const fog = new Fog('#0b1222', 12, 36);
    scene.fog = fog;
    return () => {
      scene.fog = null;
      material.dispose();
    };
  }, [scene, material]);

  useFrame((state) => {
    const u = material.uniforms;
    const viewH = state.size.height;
    const pageH = Math.max(viewH, layout.current.height || viewH * 5);
    const offset = scrollOffsetRef.current;
    const compact = state.size.width < 820;
    if (!reduced) u.uTime.value = state.clock.elapsedTime;
    u.uScroll.value = offset;
    u.uScrollPx.value = offset * (pageH - viewH);
    u.uViewH.value = viewH;
    u.uPageH.value = pageH;
    u.uAspect.value = state.size.width / Math.max(1, viewH);
    u.uSpot.value = compact ? [0.5, 0.72] : [0.72, 0.5];
    u.uSpotStrength.value = 1 - smooth(0, 0.85, clockRef.current);

    if (scene.fog instanceof Fog) {
      const centre = (offset * (pageH - viewH) + viewH * 0.5) / pageH;
      scene.fog.color.copy(gradientAt(centre, fogColor));
    }
  });

  return (
    <mesh frustumCulled={false} renderOrder={-1000} material={material}>
      <planeGeometry args={[2, 2]} />
    </mesh>
  );
}
