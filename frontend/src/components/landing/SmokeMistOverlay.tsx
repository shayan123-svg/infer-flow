import { useId } from 'react';

/**
 * Volumetric cumulus cloud & rising mist foreground bank (zero extra WebGL contexts).
 * Uses SVG fractal turbulence displacement on sunlit ivory/taupe cloud puffs so the bottom
 * and lower-left/right edges match the sculpted cloud horizon without obscuring UI text.
 */
export function SmokeMistOverlay({ scope = 'page' }: { scope?: 'page' | 'section' }) {
  const uid = useId().replace(/:/g, '');
  const filterId = `ifl-cumulus-${uid}`;

  return (
    <div className={scope === 'section' ? 'ifl-mist-foreground' : 'ifl-mist-static'} aria-hidden="true">
      <svg className="ifl-cloud-svg" viewBox="0 0 1440 420" preserveAspectRatio="none">
        <defs>
          <filter id={filterId} x="-15%" y="-25%" width="130%" height="150%">
            <feTurbulence type="fractalNoise" baseFrequency="0.009 0.016" numOctaves="4" seed="11" result="noise" />
            <feDisplacementMap in="SourceGraphic" in2="noise" scale="58" xChannelSelector="R" yChannelSelector="G" result="billow" />
            <feGaussianBlur in="billow" stdDeviation="2.4" />
          </filter>

          <radialGradient id={`${uid}-lit`} cx="48%" cy="28%" r="64%">
            <stop offset="0%" stopColor="#FFFDF9" stopOpacity="0.98" />
            <stop offset="44%" stopColor="#F2E9DB" stopOpacity="0.88" />
            <stop offset="78%" stopColor="#C4B5A2" stopOpacity="0.62" />
            <stop offset="100%" stopColor="#B5A693" stopOpacity="0" />
          </radialGradient>

          <radialGradient id={`${uid}-soft`} cx="50%" cy="34%" r="60%">
            <stop offset="0%" stopColor="#FFFDF9" stopOpacity="0.92" />
            <stop offset="52%" stopColor="#E6DCCD" stopOpacity="0.68" />
            <stop offset="100%" stopColor="#B8A996" stopOpacity="0" />
          </radialGradient>

          <linearGradient id={`${uid}-fade`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#F4EDE0" stopOpacity="0" />
            <stop offset="42%" stopColor="#F4EDE0" stopOpacity="0.24" />
            <stop offset="100%" stopColor="#F4EDE0" stopOpacity="0.95" />
          </linearGradient>
        </defs>

        <g filter={`url(#${filterId})`} className="ifl-cloud-bank ifl-cloud-bank-back">
          {/* Left rising cumulus shoulder */}
          <ellipse cx="140" cy="250" rx="260" ry="155" fill={`url(#${uid}-lit)`} />
          <ellipse cx="30" cy="185" rx="195" ry="135" fill={`url(#${uid}-soft)`} />
          <ellipse cx="315" cy="305" rx="240" ry="130" fill={`url(#${uid}-lit)`} />

          {/* Center-bottom billowing cloud shelf cradling the dashboard base */}
          <ellipse cx="560" cy="378" rx="290" ry="105" fill={`url(#${uid}-lit)`} />
          <ellipse cx="775" cy="385" rx="300" ry="100" fill={`url(#${uid}-lit)`} />
          <ellipse cx="1010" cy="370" rx="280" ry="115" fill={`url(#${uid}-soft)`} />

          {/* Right lower cloud drift */}
          <ellipse cx="1310" cy="275" rx="240" ry="145" fill={`url(#${uid}-lit)`} />
          <ellipse cx="1410" cy="215" rx="180" ry="120" fill={`url(#${uid}-soft)`} />
        </g>

        <g filter={`url(#${filterId})`} className="ifl-cloud-bank ifl-cloud-bank-front">
          <ellipse cx="95" cy="335" rx="230" ry="115" fill={`url(#${uid}-lit)`} />
          <ellipse cx="265" cy="368" rx="210" ry="96" fill={`url(#${uid}-lit)`} />
          <ellipse cx="475" cy="402" rx="230" ry="78" fill={`url(#${uid}-soft)`} />
          <ellipse cx="955" cy="404" rx="240" ry="78" fill={`url(#${uid}-soft)`} />
          <ellipse cx="1220" cy="362" rx="230" ry="104" fill={`url(#${uid}-lit)`} />
          <ellipse cx="1385" cy="338" rx="190" ry="112" fill={`url(#${uid}-lit)`} />
        </g>

        <rect x="0" y="210" width="1440" height="210" fill={`url(#${uid}-fade)`} />
      </svg>
    </div>
  );
}
