'use client';

import { Canvas } from '@react-three/fiber';
import { describeView, type GatewayView } from '../model/gateway';
import { GatewayScene } from './GatewayScene';
import styles from './visual.module.css';

type Props = { view: GatewayView; running: boolean; onFailure: () => void };

export default function GatewayCanvas({ view, running, onFailure }: Props) {
  return (
    <div className={styles.stage} role="img" aria-label={describeView(view)}>
      <Canvas
        dpr={[1, 1.5]}
        frameloop={running ? 'always' : 'never'}
        camera={{ position: [0, 0, 13.5], fov: 36 }}
        gl={{ antialias: true, alpha: true }}
        onCreated={({ gl }) => gl.domElement.addEventListener('webglcontextlost', onFailure, { once: true })}
      >
        <GatewayScene view={view} />
      </Canvas>
    </div>
  );
}
