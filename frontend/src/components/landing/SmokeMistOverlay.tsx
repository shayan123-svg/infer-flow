/**
 * Smooth GPU-composited atmospheric cumulus horizon for Section 05.
 * Uses soft radial cloud shapes + gentle layered vector silhouettes so scrolling stays 60/120fps
 * without CPU-heavy SVG feTurbulence filter re-rasterization.
 */
export function SmokeMistOverlay({ scope = 'page' }: { scope?: 'page' | 'section' }) {
  return (
    <div className={scope === 'section' ? 'ifl-mist-foreground' : 'ifl-mist-static'} aria-hidden="true">
      <div className="ifl-mist-glow" />
      <svg className="ifl-cloud-svg" viewBox="0 0 1440 420" preserveAspectRatio="none">
        <defs>
          <radialGradient id="ifl-cumulus-lit" cx="48%" cy="26%" r="66%">
            <stop offset="0%" stopColor="#FFFDF9" stopOpacity="0.96" />
            <stop offset="46%" stopColor="#F2E9DB" stopOpacity="0.82" />
            <stop offset="82%" stopColor="#C8B9A6" stopOpacity="0.45" />
            <stop offset="100%" stopColor="#B8A996" stopOpacity="0" />
          </radialGradient>
          <radialGradient id="ifl-cumulus-soft" cx="50%" cy="32%" r="62%">
            <stop offset="0%" stopColor="#FFFDF9" stopOpacity="0.88" />
            <stop offset="56%" stopColor="#E6DCCD" stopOpacity="0.58" />
            <stop offset="100%" stopColor="#B8A996" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="ifl-cumulus-fade" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#F4EDE0" stopOpacity="0" />
            <stop offset="48%" stopColor="#F4EDE0" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#F4EDE0" stopOpacity="0.96" />
          </linearGradient>
        </defs>

        <g className="ifl-cloud-bank ifl-cloud-bank-back">
          <ellipse cx="110" cy="285" rx="280" ry="150" fill="url(#ifl-cumulus-lit)" />
          <ellipse cx="290" cy="340" rx="250" ry="130" fill="url(#ifl-cumulus-soft)" />
          <ellipse cx="560" cy="388" rx="310" ry="105" fill="url(#ifl-cumulus-lit)" />
          <ellipse cx="830" cy="392" rx="320" ry="100" fill="url(#ifl-cumulus-soft)" />
          <ellipse cx="1140" cy="370" rx="270" ry="118" fill="url(#ifl-cumulus-lit)" />
          <ellipse cx="1355" cy="295" rx="240" ry="145" fill="url(#ifl-cumulus-lit)" />
        </g>

        <g className="ifl-cloud-bank ifl-cloud-bank-front">
          <ellipse cx="95" cy="355" rx="240" ry="115" fill="url(#ifl-cumulus-lit)" />
          <ellipse cx="275" cy="384" rx="220" ry="92" fill="url(#ifl-cumulus-lit)" />
          <ellipse cx="980" cy="404" rx="260" ry="80" fill="url(#ifl-cumulus-soft)" />
          <ellipse cx="1275" cy="368" rx="230" ry="105" fill="url(#ifl-cumulus-lit)" />
          <ellipse cx="1400" cy="346" rx="190" ry="110" fill="url(#ifl-cumulus-lit)" />
        </g>

        <rect x="0" y="210" width="1440" height="210" fill="url(#ifl-cumulus-fade)" />
      </svg>
    </div>
  );
}
