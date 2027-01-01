/* The API calls and SDK example were run against the backend. Docker Compose steps were not. */
export const INSTALL = `git clone https://github.com/shayan123-svg/infer-flow.git
cd infer-flow
cp .env.example backend/.env`;

export const SECRETS = `# run twice for APP_SECRET_KEY, once for PROVIDER_ENCRYPTION_KEY
openssl rand -hex 32
openssl rand -base64 32`;

export const START = `docker compose up -d postgres redis
cd backend
uv sync --locked
uv run alembic upgrade head
uv run uvicorn app.main:app --reload`;

export const REGISTER = `curl http://127.0.0.1:8000/api/v1/auth/register \\
  -H 'Content-Type: application/json' \\
  -d '{"email":"you@example.com","password":"choose-a-long-password","organization_name":"Local"}'

# copy "access_token" from the response
export TOKEN=paste-token-here`;

export const PROVIDER = `curl http://127.0.0.1:8000/api/v1/providers \\
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \\
  -d '{"provider_type":"mock","display_name":"Mock"}'

# copy "id" from the response
curl http://127.0.0.1:8000/api/v1/models \\
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \\
  -d '{"provider_id":"PROVIDER_ID","provider_model_name":"mock-small","display_name":"Mock small","capabilities":{"streaming":true}}'`;

export const KEY = `curl http://127.0.0.1:8000/api/v1/api-keys \\
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \\
  -d '{"name":"quickstart"}'

# copy "key" from the response; it is shown only once
export INFERFLOW_API_KEY=paste-key-here`;

export const REQUEST = `curl http://127.0.0.1:8000/v1/chat/completions \\
  -H "Authorization: Bearer $INFERFLOW_API_KEY" -H 'Content-Type: application/json' \\
  -d '{"model":"auto","messages":[{"role":"user","content":"Hello"}]}'`;

export const PYTHON = `# pip install openai
import os
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8000/v1", api_key=os.environ["INFERFLOW_API_KEY"])
reply = client.chat.completions.create(
    model="auto",
    messages=[{"role": "user", "content": "Hello"}],
)
print(reply.choices[0].message.content)`;
