'use client';

import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useMemo, type MutableRefObject } from 'react';
import { Color, Fog, ShaderMaterial } from 'three';
import { smooth } from './materials';
import type { StoryLayout } from './Scene';

/**
 * Page gradient + rising volumetric mist rendered inside the 3D scene, behind every object.
 * Rendering it here (instead of a second WebGL canvas on top) keeps one GPU context, lets the
 * glass refract the real backdrop, and stops the mist from washing out materials and text.
 *
 * Output is pre-compensated for the Khronos Neutral tone mapper so the brand colours land exactly.
 */

const STOPS: [number, string][] = [
  [0.0, '#0b1222'],
  [0.14, '#111c33'],
  [0.24, '#1c2c44'],
  [0.34, '#2e435d'],
  [0.44, '#4c6682'],
  [0.54, '#788f9f'],
  [0.64, '#b6bab4'],
  [0.74, '#d6cfc2'],
  [0.84, '#eae2d4'],
  [1.0, '#f4ede0'],
];

const hexToVec = (hex: string) => {
  const c = new Color(hex);
  // Color.set() converts sRGB -> linear; we want raw sRGB triplets for in-shader mixing.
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

float fbm3(vec2 p) {
  float v = 0.0;
  float a = 0.5;
  mat2 r = mat2(0.8, 0.6, -0.6, 0.8);
  for (int i = 0; i < 3; i++) {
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

// Inverse of Khronos PBR Neutral (ignoring its <1% desaturation term).
vec3 invNeutral(vec3 t) {
  const float startC = 0.76;
  const float d = 0.24;
  vec3 c = t;
  float peak = max(t.r, max(t.g, t.b));
  if (peak > startC) {
    float p = d * d / (1.0 - min(peak, 0.995)) - d + startC;
    c *= p / peak;
  }
  float m = min(c.r, min(c.g, c.b));
  float off = m < 0.04 ? sqrt(max(m, 0.0) / 6.25) - m : 0.04;
  return c + off;
}

void main() {
  vec2 uv = vUv;
  float pageY = clamp((uScrollPx + (1.0 - uv.y) * uViewH) / max(uPageH, 1.0), 0.0, 1.0);
  vec3 col = gradient(pageY);

  // Soft studio light pool behind the hero object.
  vec2 sd = (uv - uSpot) * vec2(uAspect, 1.0);
  col += vec3(0.05, 0.062, 0.085) * uSpotStrength * exp(-dot(sd, sd) * 2.4);

  // Gentle optical vignette, stronger on the dark chapters.
  vec2 vv = (uv - 0.5) * vec2(uAspect * 0.7, 1.0);
  col *= 1.0 - dot(vv, vv) * mix(0.34, 0.07, smoothstep(0.35, 0.8, pageY));

  // Rising volumetric smoke & mist: domain-warped FBM advecting upward from y = 0 -> y = 1.
  vec2 p = vec2(uv.x * uAspect, uv.y);
  float t = uTime;
  vec2 q = vec2(
    fbm2(p * 1.45 + vec2(0.04 * t, -0.16 * t)),
    fbm2(p * 1.65 + vec2(-0.035 * t, -0.22 * t) + vec2(4.2, 1.7))
  );
  float cloudBase = fbm3(p * 1.42 + q * 1.32 + vec2(0.012 * t, -0.18 * t));
  float cloudDetail = fbm2(p * 3.1 - q * 0.78 + vec2(-0.028 * t, -0.32 * t));
  float cloudField = cloudBase * 0.65 + cloudDetail * 0.35;

  // Sculptural directional top-right lighting for visible 3D cumulus depth.
  float cloudOffset = fbm2((p + vec2(-0.065, -0.075)) * 1.42 + q * 1.32 + vec2(0.012 * t, -0.18 * t));
  float crest = pow(clamp((cloudBase - cloudOffset) * 8.2 + 0.46, 0.0, 1.0), 1.3);

  float plumes = smoothstep(0.28, 0.72, cloudField);
  float wisps = smoothstep(0.46, 0.86, cloudDetail);

  float boost = smoothstep(0.62, 0.96, uScroll);
  float leftMound = exp(-pow((uv.x - 0.14) / 0.25, 2.0)) * smoothstep(0.62, 0.04, uv.y);
  float rightMound = exp(-pow((uv.x - 0.90) / 0.22, 2.0)) * smoothstep(0.48, 0.02, uv.y);
  float bottomBank = pow(clamp(1.0 - uv.y * 1.65, 0.0, 1.0), 1.15);
  float risingCurtain = pow(clamp(1.0 - uv.y * 0.58, 0.0, 1.0), 0.95);

  float bankShape = bottomBank * (0.28 + 0.72 * boost) + (leftMound * 0.82 + rightMound * 0.48) * boost;
  float bankAlpha = bankShape * (0.46 + 0.74 * plumes);
  float veilAlpha = risingCurtain * (0.1 + 0.12 * boost) * plumes + wisps * 0.1;
  float density = clamp(bankAlpha + veilAlpha, 0.0, 0.92);

  vec3 mistShadow = mix(vec3(0.26, 0.35, 0.48), vec3(0.71, 0.65, 0.58), smoothstep(0.22, 0.72, pageY));
  vec3 mistCrest = mix(vec3(0.82, 0.88, 0.95), vec3(1.0, 0.996, 0.984), smoothstep(0.18, 0.68, pageY));
  vec3 mist = mix(mistShadow, mistCrest, mix(0.06, 1.0, crest));
  col = mix(col, mist, density);

  // Blue-noise-ish dither to kill gradient banding.
  col += (hash(gl_FragCoord.xy + fract(uTime * 0.37) * 31.0) - 0.5) / 255.0;

  gl_FragColor = vec4(invNeutral(srgbToLinear(clamp(col, 0.0, 1.0))), 1.0);
}
`;

/** Same gradient in JS, used for depth fog so distant parts melt into the page colour. */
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
        uniforms: {
          uTime: { value: 4.2 },
          uScroll: { value: 0 },
          uScrollPx: { value: 0 },
          uViewH: { value: 1 },
          uPageH: { value: 1 },
          uAspect: { value: 1 },
          uSpot: { value: [0.74, 0.5] },
          uSpotStrength: { value: 1 },
        },
      }),
    [],
  );

  useEffect(() => {
    const fog = new Fog('#0b1222', 11, 34);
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
    u.uSpot.value = compact ? [0.5, 0.72] : [0.74, 0.5];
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
