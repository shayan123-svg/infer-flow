import type { Metadata } from 'next';
import { LandingPage } from '@/components/marketing/LandingPage';

export const metadata: Metadata = {
  title: 'InferFlow | Self-hosted LLM gateway',
  description: 'Connect your model providers to one self-hosted gateway with policy routing, opt-in caching and usage tracking. Bring your own keys.',
};

export default function Home() {
  return <LandingPage />;
}
