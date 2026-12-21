import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'InferFlow | Overview',
  description: 'Local inference gateway status and workspace overview.',
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
