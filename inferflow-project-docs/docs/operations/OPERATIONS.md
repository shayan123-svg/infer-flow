# Operations Runbook

## 1. Health checks

- Liveness: process is running.
- Readiness: required DB/cache dependencies are reachable.
- Provider health: separate from API readiness; one provider outage should not make the whole API unready if other routes remain usable.

## 2. Common failures

### PostgreSQL unavailable
- Check container status and logs.
- Check disk space and volume permissions.
- Verify connection configuration.
- Do not delete the volume as a first response.

### Redis unavailable
- Check container health and memory.
- If exact cache is optional, bypass cache safely.
- Do not bypass rate limiting or coordination controls that are security-critical.

### Provider timeout/rate limit
- Inspect normalized error and provider attempt metadata.
- Verify provider status/credentials/quota.
- Respect Retry-After where applicable.
- Avoid unbounded retries.

### Ollama unavailable
- Confirm service is running and model is installed.
- Mark local provider unavailable.
- Route to another eligible provider only if policy permits.

### Memory pressure
- Inspect process RSS, Redis memory, queue depth and DB pool.
- Check unbounded buffers, response retention and worker concurrency.
- Reduce concurrency before increasing resource limits.

## 3. Backup and restore

Provide scripts for:
- PostgreSQL logical backup.
- Backup verification.
- Restore into a clean test database.
- Retention and deletion.

A backup is not considered reliable until a restore drill succeeds. Encrypt backups if they contain sensitive data. Keep provider encryption keys backed up separately and securely; without the key, encrypted credentials cannot be recovered.

## 4. Release checklist

- Tests and static checks pass.
- Migrations reviewed and tested.
- Security scan reviewed.
- Secrets not present in image, logs or repository.
- Backup completed.
- Restore plan available.
- Health checks pass.
- Resource limits configured.
- Release notes and known limitations documented.
- Rollback procedure tested.

## 5. Incident response

For suspected provider-key exposure:
1. Revoke/rotate the affected key at provider.
2. Disable the credential in InferFlow.
3. Review audit and access logs.
4. Rotate InferFlow encryption key if compromise is suspected, following a controlled re-encryption plan.
5. Document timeline and remediation.
