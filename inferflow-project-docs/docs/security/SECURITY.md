# Security Requirements and Threat Model

## 1. Security objectives

Confidentiality of provider credentials and user data, tenant isolation, integrity of routing policies and audit records, and availability under abusive or faulty traffic.

## 2. Trust boundaries

- Browser to frontend/API.
- External client to inference gateway.
- API to database/Redis.
- Backend to external model providers.
- Backend to local Ollama.
- Agent/model output to privileged application tools.
- Container network to host network.

Treat all boundaries as untrusted.

## 3. Authentication

- Dashboard: secure session or well-reviewed OIDC integration.
- Password authentication, if used: Argon2id.
- Client API keys: high-entropy random values shown once; store only a strong hash (e.g. SHA-256/HMAC with server-side pepper or suitable password-hash approach), plus prefix for lookup.
- Support expiry, revocation and rotation.
- Never use a browser-stored long-lived provider key.

## 4. Authorization

- Enforce tenant scope in service/repository layer.
- Roles: owner, admin, developer, viewer.
- Separate control-plane permissions from inference permissions.
- Require explicit authorization for provider credential changes, policy edits and key revocation.
- Test IDOR and cross-tenant access paths.

## 5. Provider secrets

- Encrypt credentials at rest with authenticated encryption such as AES-256-GCM or ChaCha20-Poly1305.
- Encryption key is external to the DB and versioned for rotation.
- Never return ciphertext or plaintext to browser.
- Decrypt only immediately before provider use.
- Redact headers and exception details.
- `.env` is local-only, ignored by Git, permission-restricted and represented by `.env.example` with placeholders.

## 6. Input and output handling

- Enforce request body and message size limits.
- Validate supported model IDs and parameters.
- Set provider timeouts and output-token limits.
- Treat prompt text, retrieved content and model outputs as untrusted.
- Escape output in UI.
- Validate structured output against schemas.
- Do not execute model-generated code or shell commands.
- Prevent prompt injection from granting tool permissions.

## 7. Agent/tool restrictions

- No unrestricted shell or filesystem tool.
- No arbitrary SQL tool.
- No access to environment variables or secret stores.
- No arbitrary URL fetch tool.
- Tools must be narrow, typed, allowlisted and tenant-scoped.
- Agent output is advisory and must pass deterministic policy validation.
- Apply graph step limits, timeouts, token budgets and maximum tool-call counts.

## 8. Network protections

- Restrict outbound destinations where feasible.
- Prevent SSRF: block loopback/private/link-local/metadata ranges for any user-configurable fetch functionality.
- Do not expose Postgres/Redis/Ollama admin interfaces publicly.
- Bind local infrastructure ports to localhost or private Compose network.
- Apply CORS allowlist and trusted-host configuration.
- Use TLS for non-loopback deployment.

## 9. Abuse controls

- Per-key and per-tenant rate limits.
- Request/concurrency limits.
- Token/output budgets.
- Queue limits and backpressure.
- Bounded retries with jitter.
- Circuit breakers/cooldowns.
- Maximum payload and stream duration.

## 10. Audit and incident response

Audit provider configuration changes, key creation/revocation, policy changes, role changes and sensitive administrative actions. Logs must not contain secrets. Document credential rotation and suspected compromise procedure.

## 11. Security testing

- Authentication and authorization tests.
- Cross-tenant access tests.
- API key revocation tests.
- Secret redaction tests.
- Request-size/rate-limit tests.
- SSRF tests if URL fetching exists.
- Dependency and container scans.
- Agent prompt-injection/tool-boundary tests.
- Backup access and file permission review.

## 12. Local deployment caveat

Local-first does not automatically mean secure. A local service bound to `0.0.0.0` may be reachable from the LAN. Default to loopback bindings, strong local credentials and no public ports for databases/caches.
