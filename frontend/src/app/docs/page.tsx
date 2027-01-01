import type { Metadata } from 'next';
import Link from 'next/link';

export const metadata: Metadata = { title: 'Introduction | InferFlow docs' };

export default function DocsIntro() {
  return (
    <>
      <h1>InferFlow documentation</h1>
      <p>InferFlow is a self-hosted gateway between your application and your model providers. Your application sends an OpenAI-style chat request with an InferFlow API key. InferFlow checks the key and limits, looks in the cache if you enabled it, picks a model by your routing policy, calls the provider and records usage.</p>
      <h2>Supported provider types</h2>
      <p><code>openai_compatible</code>, <code>gemini</code>, <code>openrouter</code>, <code>ollama</code>, and <code>mock</code> for testing.</p>
      <h2>Compatibility limits</h2>
      <p>The endpoint covers chat completions only, so it is not a full replacement for the OpenAI API. Message content must be a string, unknown parameters such as <code>n</code> or <code>stream_options</code> are rejected with a 422, and there is no <code>/v1/models</code> route. There is no InferFlow SDK yet; use an OpenAI SDK.</p>
      <h2>Next</h2>
      <p><Link href="/docs/quickstart">Follow the Quickstart</Link> to send your first request. More guides and the API reference are planned.</p>
    </>
  );
}
