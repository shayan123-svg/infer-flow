'use client';

import { Environment, Lightformer } from '@react-three/drei';
import { CORAL } from './materials';

/**
 * Product-photography lighting: a baked studio environment of softbox strips gives crisp,
 * architectural edge highlights on anodised metal and optical glass without blotchy bloom.
 */
export function StudioLights() {
  return (
    <>
      <ambientLight intensity={0.22} />
      <directionalLight position={[5, 7, 6]} intensity={1.15} color="#fff4ea" />
      <directionalLight position={[-6, 2.5, -5]} intensity={0.8} color="#a4bae0" />
      <Environment resolution={128} frames={1}>
        <color attach="background" args={['#09101f']} />
        {/* Overhead softbox */}
        <Lightformer form="rect" intensity={1.6} color="#ffffff" position={[0, 7, 1]} scale={[10, 3, 1]} target={[0, 0, 0]} />
        {/* Tall key strip (right) and fill strip (left): slim architectural highlights */}
        <Lightformer form="rect" intensity={2.6} color="#fff6ec" position={[6.5, 1.2, 4.2]} scale={[0.42, 8.5, 1]} target={[0, 0, 0]} />
        <Lightformer form="rect" intensity={1.65} color="#dce6ff" position={[-6.5, 0.8, 3.2]} scale={[0.35, 8.5, 1]} target={[0, 0, 0]} />
        {/* Subtle rim strip from behind for silhouette separation */}
        <Lightformer form="rect" intensity={2.1} color="#ffffff" position={[0, 2.2, -6]} scale={[9, 0.4, 1]} target={[0, 0, 0]} />
        {/* Warm floor bounce */}
        <Lightformer form="rect" intensity={0.55} color="#f4ede0" position={[0, -6, 1]} scale={[12, 12, 1]} target={[0, 0, 0]} />
        {/* Faint coral kicker */}
        <Lightformer form="ring" intensity={0.65} color={CORAL} position={[4.5, -2.5, -3.5]} scale={1.1} target={[0, 0, 0]} />
      </Environment>
    </>
  );
}
