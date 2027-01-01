import type { Metadata } from 'next';
import { CodeBlock } from '@/components/ui/CodeBlock';
import { INSTALL, KEY, PROVIDER, PYTHON, REGISTER, REQUEST, SECRETS, START } from './snippets';

export const metadata: Metadata = { title: 'Quickstart | InferFlow docs' };

const STEPS = [
  { title: '1. Get the code', text: 'You need Git, Docker with Compose, Python 3.12 or newer and uv.', label: 'Shell', code: INSTALL },
  { title: '2. Set secrets', text: 'In backend/.env set APP_SECRET_KEY and PROVIDER_ENCRYPTION_KEY, replace the two database and Redis passwords (also inside DATABASE_URL and REDIS_URL), and set ENABLE_MOCK_PROVIDER=true. Copy the same file to .env in the repository root so Compose uses the same passwords.', label: 'Generate values', code: SECRETS },
  { title: '3. Start the services', text: 'The API listens on port 8000.', label: 'Shell', code: START },
  { title: '4. Create an account', text: 'The first call creates your user and organization. The token lasts 60 minutes.', label: 'curl', code: REGISTER },
  { title: '5. Add the test provider', text: 'The mock provider echoes your message, so you need no paid key. Set the streaming capability if you want to stream; otherwise streaming requests find no eligible model.', label: 'curl', code: PROVIDER },
  { title: '6. Create an API key', text: 'Your application uses this key, not the login token.', label: 'curl', code: KEY },
  { title: '7. Send a request', text: 'With model set to auto, the routing policy chooses.', label: 'curl', code: REQUEST },
  { title: '8. Or use the OpenAI Python SDK', text: 'Point it at your instance.', label: 'Python', code: PYTHON },
];

export default function Quickstart() {
  return (
    <>
      <h1>Quickstart</h1>
      <p>Run InferFlow locally and send a request.</p>
      {STEPS.map((step) => (
        <section key={step.title}>
          <h2>{step.title}</h2>
          <p>{step.text}</p>
          <CodeBlock label={step.label} code={step.code} />
        </section>
      ))}
    </>
  );
}
