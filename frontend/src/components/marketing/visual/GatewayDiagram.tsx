import { describeView, type GatewayView } from '../model/gateway';
import { APP, CACHE, PROVIDER_NODES, PROVIDER_Y, ROUTER } from './layout';
import styles from './visual.module.css';

const sx = (x: number) => 200 + x * 60;
const sy = (y: number) => 224 - y * 60;

/** Lightweight renderer for small screens, reduced motion and browsers without WebGL. */
export function GatewayDiagram({ view }: { view: GatewayView }) {
  const hit = view.mode === 'cache-hit';
  const line = (on: boolean) => (on ? styles.pathOn : styles.path);

  return (
    <svg className={styles.diagram} viewBox="0 0 400 450" role="img" aria-label={describeView(view)}>
      <rect x="112" y={sy(CACHE[1]) - 40} width="176" height="184" rx="14" className={view.mode === 'security' ? styles.boundary : styles.shell} />
      <path d={`M200 ${sy(APP[1]) + 18} V${sy(CACHE[1]) - 18}`} className={line(true)} />
      {hit && <path d={`M182 ${sy(CACHE[1])} C 70 ${sy(CACHE[1])}, 70 ${sy(APP[1])}, 152 ${sy(APP[1])}`} className={styles.pathHit} />}
      <path d={`M200 ${sy(CACHE[1]) + 18} V${sy(ROUTER[1]) - 20}`} className={line(!hit)} />
      {PROVIDER_NODES.map((p, index) => {
        const offline = view.offline.includes(p.id);
        const active = !hit && !offline && (view.mode === 'routing' || view.target ? view.target === p.id : true);
        const labelY = sy(PROVIDER_Y) + (index % 2 ? 56 : 34);
        return (
          <g key={p.id}>
            <path d={`M200 ${sy(ROUTER[1]) + 20} C 200 ${sy(ROUTER[1]) + 80}, ${sx(p.x)} ${sy(PROVIDER_Y) - 70}, ${sx(p.x)} ${sy(PROVIDER_Y) - 16}`} className={line(active)} />
            <rect x={sx(p.x) - 26} y={sy(PROVIDER_Y) - 16} width="52" height="32" rx="6" className={offline ? styles.nodeOff : active ? styles.nodeOn : styles.node} />
            <text x={sx(p.x)} y={labelY} className={styles.label}>{offline ? `${p.label} (offline)` : p.label}</text>
          </g>
        );
      })}
      <rect x="152" y={sy(APP[1]) - 18} width="96" height="36" rx="8" className={styles.node} />
      <text x="200" y={sy(APP[1]) + 4} className={styles.label}>Your app</text>
      <circle cx="200" cy={sy(CACHE[1])} r="18" className={hit ? styles.nodeOn : styles.node} />
      <text x="226" y={sy(CACHE[1]) + 4} className={styles.labelStart}>Cache</text>
      <path d={`M200 ${sy(ROUTER[1]) - 20} l20 20 -20 20 -20 -20 Z`} className={view.mode === 'routing' ? styles.nodeOn : styles.node} />
      <text x="228" y={sy(ROUTER[1]) + 4} className={styles.labelStart}>Router</text>
    </svg>
  );
}
