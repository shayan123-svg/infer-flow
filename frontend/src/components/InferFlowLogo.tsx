import { useId } from 'react';

type InferFlowLogoProps = {
  size?: number;
  variant?: 'badge' | 'mark';
  className?: string;
};

/**
 * Vector emblem faithful to images/Logo.png:
 * Four coral data packets flowing into two sculpted frosted-slate S-ribbons
 * with warm coral inner glow inside a midnight-navy badge.
 */
export function InferFlowLogo({ size = 28, variant = 'badge', className }: InferFlowLogoProps) {
  const uid = useId().replace(/:/g, '');

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 120 120"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={`${uid}-bg`} x1="60" y1="0" x2="60" y2="120" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#080D1B" />
          <stop offset="68%" stopColor="#0E192F" />
          <stop offset="100%" stopColor="#162542" />
        </linearGradient>

        <radialGradient id={`${uid}-mist`} cx="50%" cy="100%" r="72%" fx="50%" fy="98%">
          <stop offset="0%" stopColor="#F4EDE0" stopOpacity="0.46" />
          <stop offset="48%" stopColor="#B8C0CC" stopOpacity="0.16" />
          <stop offset="100%" stopColor="#0E192F" stopOpacity="0" />
        </radialGradient>

        <linearGradient id={`${uid}-sq`} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#FFA27E" />
          <stop offset="100%" stopColor="#FF6B5B" />
        </linearGradient>

        <linearGradient id={`${uid}-upper-glass`} x1="28" y1="48" x2="102" y2="28" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#5D7496" stopOpacity="0.65" />
          <stop offset="42%" stopColor="#B8CAE2" stopOpacity="0.88" />
          <stop offset="85%" stopColor="#E1EAF6" stopOpacity="0.95" />
          <stop offset="100%" stopColor="#94A9C7" stopOpacity="0.82" />
        </linearGradient>

        <linearGradient id={`${uid}-upper-coral`} x1="36" y1="53" x2="100" y2="31" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FF6B5B" stopOpacity="0.32" />
          <stop offset="55%" stopColor="#FF7D63" stopOpacity="0.86" />
          <stop offset="100%" stopColor="#FFC79E" stopOpacity="0.96" />
        </linearGradient>

        <linearGradient id={`${uid}-lower-glass`} x1="28" y1="88" x2="94" y2="52" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#7C94B8" stopOpacity="0.72" />
          <stop offset="45%" stopColor="#BCCCE2" stopOpacity="0.88" />
          <stop offset="100%" stopColor="#E2EBF8" stopOpacity="0.92" />
        </linearGradient>

        <linearGradient id={`${uid}-lower-coral`} x1="32" y1="88" x2="92" y2="54" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FF6B5B" stopOpacity="0.48" />
          <stop offset="55%" stopColor="#FF7D62" stopOpacity="0.9" />
          <stop offset="100%" stopColor="#FFD0AA" stopOpacity="0.95" />
        </linearGradient>

        <linearGradient id={`${uid}-trail`} x1="20" y1="0" x2="42" y2="0" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FF7F66" stopOpacity="0.55" />
          <stop offset="100%" stopColor="#94A9C7" stopOpacity="0" />
        </linearGradient>
      </defs>

      {variant === 'badge' && (
        <>
          <rect x="2" y="2" width="116" height="116" rx="28" fill={`url(#${uid}-bg)`} />
          <rect x="2" y="2" width="116" height="116" rx="28" fill={`url(#${uid}-mist)`} />
          <rect
            x="2.75"
            y="2.75"
            width="114.5"
            height="114.5"
            rx="27.25"
            stroke="rgba(222, 232, 248, 0.16)"
            strokeWidth="1.5"
          />
        </>
      )}

      {/* Subtle flow filaments from coral input packets */}
      <path d="M35 49.5H48" stroke={`url(#${uid}-trail)`} strokeWidth="2.2" strokeLinecap="round" />
      <path d="M25 54.5H44" stroke={`url(#${uid}-trail)`} strokeWidth="2" strokeLinecap="round" />
      <path d="M32 61.5H47" stroke={`url(#${uid}-trail)`} strokeWidth="2.2" strokeLinecap="round" />
      <path d="M26 67.5H41" stroke={`url(#${uid}-trail)`} strokeWidth="1.8" strokeLinecap="round" />

      {/* Four staggered coral data packets */}
      <rect x="28" y="45.5" width="8.5" height="8.5" rx="2.1" fill={`url(#${uid}-sq)`} />
      <rect x="17.5" y="50.5" width="8.5" height="8.5" rx="2.1" fill={`url(#${uid}-sq)`} />
      <rect x="25.5" y="57.5" width="8.5" height="8.5" rx="2.1" fill={`url(#${uid}-sq)`} />
      <rect x="18.5" y="63.5" width="8.5" height="8.5" rx="2.1" fill={`url(#${uid}-sq)`} />

      {/* Upper S-ribbon: frosted glass wave with warm coral underside */}
      <path
        d="M35 49.5C47 49.5 52 29.5 72 29.5H101.5C98.5 37.5 91.5 42.5 79 42.5H65C54 42.5 49 54 35 54V49.5Z"
        fill={`url(#${uid}-upper-glass)`}
      />
      <path
        d="M37 54.2C50.5 54.2 55 41.2 71.5 41.2H93.2C97.8 39 100.4 34.4 101.5 29.5C99.4 38.6 93.8 46.8 78.5 46.8H65.5C55 46.8 49.5 57.5 35.5 57.5L37 54.2Z"
        fill={`url(#${uid}-upper-coral)`}
      />
      <path
        d="M35.5 49.5C47.2 49.5 52.2 29.7 72 29.7H101"
        stroke="rgba(235, 243, 255, 0.78)"
        strokeWidth="1.2"
        strokeLinecap="round"
      />

      {/* Lower S-ribbon: sculptural curve forming the F stem & mid arm */}
      <path
        d="M30.5 89C31 76 41 72 47.5 64C54 56 58.5 51.5 73 51.5H93.5C90 60 83 63.5 71 64.5C61 65.5 56 71.5 49.5 79.5C43.5 86.8 37.5 89 30.5 89Z"
        fill={`url(#${uid}-lower-glass)`}
      />
      <path
        d="M31.5 89C38.5 89 45.5 86.8 53 77.8C59.5 70 63.5 64.8 73.5 64.2C84.2 63.6 90.2 59.5 93.5 51.5C90.8 61.5 84.5 68.8 71.8 69.5C63.5 70 59.5 75.2 53.5 82.8C47.5 90.2 38.5 91.2 30.5 89.8L31.5 89Z"
        fill={`url(#${uid}-lower-coral)`}
      />
      <path
        d="M31.2 88.2C32 76.2 41.2 72.2 47.8 64.2C54.2 56.2 58.6 51.7 73 51.7H93"
        stroke="rgba(235, 243, 255, 0.74)"
        strokeWidth="1.2"
        strokeLinecap="round"
      />
    </svg>
  );
}
