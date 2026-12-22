import type { Metadata } from 'next';
import { LandingPage } from '@/components/landing/LandingPage';

export const metadata: Metadata = {
  title: 'InferFlow | Managed LLM gateway',
  description:
    'InferFlow is a managed, OpenAI-compatible LLM gateway: bring your own provider keys, route by policy, and observe usage from metadata only.',
};

export default function Home() {
  return <LandingPage />;
}
