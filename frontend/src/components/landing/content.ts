export const chapters = [
  { id: 'hero', number: '01', label: 'Hero' },
  { id: 'providers', number: '02', label: 'Provider Connection' },
  { id: 'security', number: '03', label: 'Security' },
  { id: 'routing', number: '04', label: 'Intelligent Routing' },
  { id: 'one-api', number: '05', label: 'One API' },
] as const;

export type ChapterId = (typeof chapters)[number]['id'];

export const integrationSnippet = [
  'from openai import OpenAI',
  '',
  'client = OpenAI(',
  '    base_url="https://api.inferflow.com/v1",',
  '    api_key="INFERFLOW_API_KEY",',
  ')',
  '',
  'res = client.chat.completions.create(',
  '    model="auto",',
  '    messages=[{"role": "user", "content": "Hi"}],',
  ')',
];

export const securityHighlights = [
  'AES-256-GCM at rest',
  'External master key',
  'Hashed InferFlow keys',
  'Zero raw prompt storage',
  'Strict tenant isolation',
  'Key rotation & audit logs',
];

export const routingFactors = ['Cost', 'Latency', 'Capabilities', 'Fallback', 'Cache'];

export const metadataFields = ['Selected model', 'Tokens', 'Latency', 'Estimated cost', 'Status'];

export const deploymentChoices = [
  {
    name: 'InferFlow Cloud',
    detail: 'Managed gateway with fast onboarding and centralized metadata analytics.',
  },
  {
    name: 'Self-Hosted',
    detail: 'Deploy inside your own VPC so provider credentials never leave your network.',
  },
];
