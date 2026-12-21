# Data Model and Persistence

## 1. Database principles

PostgreSQL is the source of truth. Redis is ephemeral coordination/cache, not the only copy of important business records. Use UUID identifiers, UTC timestamps, foreign keys, explicit indexes and Alembic migrations.

## 2. Initial entities

### users
- id
- email (unique, normalized)
- password_hash or external identity subject
- is_active
- created_at, updated_at

### organizations
- id
- name
- slug
- created_at

### memberships
- id
- organization_id
- user_id
- role
- created_at

### api_keys
- id
- organization_id
- name
- key_prefix (non-secret lookup prefix)
- key_hash
- scopes
- expires_at
- last_used_at
- revoked_at
- created_at

### providers
- id
- organization_id
- provider_type
- display_name
- encrypted_credentials
- credential_key_version
- enabled
- created_at, updated_at

### models
- id
- provider_id
- provider_model_name
- display_name
- capabilities JSONB
- context_window (nullable if unknown)
- enabled
- created_at, updated_at

### routing_policies
- id
- organization_id
- name
- strategy
- configuration JSONB
- version
- is_active
- created_at, updated_at

### inference_requests
- id
- organization_id
- api_key_id
- idempotency_key (nullable)
- status
- task_type
- routing_policy_id and policy_version
- selected_model_id
- cache_status
- gateway_latency_ms
- provider_latency_ms
- error_code (nullable)
- created_at, completed_at

### inference_attempts
- id
- inference_request_id
- model_id
- attempt_number
- status
- provider_request_id (nullable)
- provider_latency_ms
- error_code (nullable)
- created_at, completed_at

### usage_records
- id
- inference_request_id
- inference_attempt_id (nullable)
- input_tokens (nullable)
- output_tokens (nullable)
- usage_source (`provider_reported`, `estimated`, `unknown`)
- estimated_cost
- actual_cost (nullable; only when authoritative source exists)
- currency
- pricing_snapshot JSONB
- created_at

### cache_metadata
- id
- organization_id
- cache_key_hash
- cache_type
- model_id
- prompt_version
- expires_at
- created_at

### benchmark_runs / benchmark_results
Store suite/version, model, configuration, sample count, success, latency, usage, cost and evaluation output metadata. Avoid storing sensitive prompts by default.

### audit_logs
Store actor, organization, action, target type/id, timestamp, outcome and safe metadata. Never store secrets or raw credentials.

## 3. Tenant isolation

Every tenant-owned record must carry organization scope directly or through a rigorously enforced parent relationship. Repository methods must require tenant scope. Consider PostgreSQL row-level security as defense in depth after application-level tests are established.

## 4. Retention

- Raw prompt/response content: off by default.
- Request metadata: configurable retention.
- Audit events: longer retention policy, configurable.
- Provider credentials: delete on disconnect/revoke.
- Cache entries: TTL and explicit invalidation.
- Benchmark content: use synthetic/public fixtures unless user opts in.

## 5. Migrations

Use Alembic. Migrations must be forward-only in normal release workflow, reviewed, tested against an empty DB and an existing DB snapshot, and accompanied by backup guidance for destructive changes.
