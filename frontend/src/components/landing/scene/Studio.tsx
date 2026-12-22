'use client';

import { Environment, Lightformer } from '@react-three/drei';
import { Bloom, EffectComposer, ToneMapping } from '@react-three/postprocessing';
import { ToneMappingMode } from 'postprocessing';
import { CORAL } from './materials';

/**
 * Product-photography lighting: a baked studio environment of long softbox strips gives the
 * crisp, controlled edge highlights on machined metal and glass. Only two real-time lights.
 */
export function StudioLights() {
  return (
    <>
      <ambientLight intensity={0.1} />
      <directionalLight position={[5, 7, 6]} intensity={1.05} color="#fff3e8" />
      <directionalLight position={[-6, 2.5, -5]} intensity={0.7} color="#9fb5dc" />
      <Environment resolution={256} frames={1}>
        <color attach="background" args={['#070a12']} />
        {/* Overhead softbox */}
        <Lightformer form="rect" intensity={2.1} color="#ffffff" position={[0, 7, 1]} scale={[10, 3.2, 1]} target={[0, 0, 0]} />
        {/* Tall key strip (right) and fill strip (left): vertical highlights on cylinders */}
        <Lightformer form="rect" intensity={5.2} color="#fff5ea" position={[5.5, 1.2, 3.5]} scale={[0.55, 8, 1]} target={[0, 0, 0]} />
        <Lightformer form="rect" intensity={2.4} color="#dbe5ff" position={[-5.5, 0.8, 2.5]} scale={[0.4, 8, 1]} target={[0, 0, 0]} />
        {/* Thin rim strip from behind for silhouette separation */}
        <Lightformer form="rect" intensity={3.2} color="#ffffff" position={[0, 2.2, -6]} scale={[9, 0.45, 1]} target={[0, 0, 0]} />
        {/* Warm floor bounce */}
        <Lightformer form="rect" intensity={0.55} color="#f4ede0" position={[0, -6, 1]} scale={[12, 12, 1]} target={[0, 0, 0]} />
        {/* Faint coral kicker so metal picks up the brand accent */}
        <Lightformer form="ring" intensity={0.9} color={CORAL} position={[4.5, -2.5, -3.5]} scale={1.1} target={[0, 0, 0]} />
      </Environment>
    </>
  );
}

export function StudioEffects({ compact }: { compact: boolean }) {
  return (
    <EffectComposer multisampling={compact ? 0 : 0}>
      <Bloom mipmapBlur luminanceThreshold={1} luminanceSmoothing={0.18} intensity={0.22} radius={0.5} />
      <ToneMapping mode={ToneMappingMode.NEUTRAL} />
    </EffectComposer>
  );
}
