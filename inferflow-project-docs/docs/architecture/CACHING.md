# Caching Specification

## 1. Cache modes

### Exact cache
A deterministic cache for identical eligible requests. Use Redis for response payloads and optional Postgres metadata for audit/management.

### Semantic cache
An opt-in approximate cache using embeddings and pgvector. It may return an answer for a semantically similar query only when the policy explicitly permits it and strict eligibility checks pass.

## 2. Exact cache key

Canonical key material must include all response-affecting dimensions:
- tenant/organization ID;
- provider/model identity or routing compatibility class;
- system prompt and prompt-template version;
- messages and relevant request parameters;
- temperature/top-p/seed where supported;
- tools/tool schemas and response format;
- model/API version;
- policy or cache namespace version.

Hash canonical serialized material. Never include raw API credentials.

## 3. Exact cache eligibility

Default to opt-in. Exclude:
- sensitive/personal data unless explicitly approved by policy;
- requests requiring current/live information;
- tool calls or side effects;
- non-deterministic/randomized generation unless seed and semantics guarantee repeatability;
- streaming requests until correct replay semantics are implemented;
- requests with unsupported or unknown response-affecting parameters.

## 4. Semantic cache safeguards

- Disabled by default.
- Tenant-scoped vector search.
- Configurable embedding model/version.
- Conservative similarity threshold validated on evaluation data.
- Filter by model family, prompt version, task type and response format.
- Reject if request is sensitive, personalized, time-dependent, tool-using or ambiguous.
- Record cache hit reason and similarity score.
- Provide per-tenant and per-policy disable switch.
- Never treat similarity as proof of equivalence.

## 5. Invalidation and TTL

- TTL required for every entry.
- Invalidate on model/prompt/policy changes where relevant.
- Support manual namespace invalidation.
- Avoid caching provider errors by default.
- Use bounded payload sizes and memory limits.

## 6. Tests

- Same request and tenant can hit exact cache.
- Different tenant cannot hit same entry.
- Parameter changes create different keys.
- Expired entries miss.
- Sensitive/ineligible request bypasses cache.
- Semantic cache disabled means no vector lookup.
- Similarity match with incompatible metadata is rejected.
