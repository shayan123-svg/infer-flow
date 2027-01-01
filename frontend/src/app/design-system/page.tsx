import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { Gallery } from './Gallery';

export const metadata: Metadata = { title: 'Design system | InferFlow', robots: { index: false } };

/** Development-only preview of shared primitives. */
export default function DesignSystemPage() {
  if (process.env.NODE_ENV === 'production') notFound();
  return <Gallery />;
}
