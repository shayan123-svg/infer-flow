import '@fontsource/instrument-serif/400.css';
import '@fontsource/instrument-serif/400-italic.css';
import 'geist/css/mono.css';
import 'geist/css/sans.css';
import type { Metadata } from 'next';
import '@/styles/tokens.css';
import './globals.css';

export const metadata: Metadata = {
  title: 'InferFlow | LLM gateway',
  description: 'An OpenAI-compatible LLM gateway in development, with one endpoint for configured providers and routing policies.',
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
