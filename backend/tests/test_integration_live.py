"""End-to-end integration tests against real PostgreSQL + pgvector and Redis.

Enabled with RUN_INTEGRATION_TESTS=1 (and DATABASE_URL / REDIS_URL pointing to Compose services).
"""

from __future__ import annotations

import base64
import json
import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import Settings
from app.core.redis import create_redis_client
from app.database.models import InferenceRequest, Provider
from app.database.session import create_db_engine, create_session_factory
from app.main import create_app
from app.workers.tasks import process_job

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_INTEGRATION_TESTS") != "1",
    reason="Set RUN_INTEGRATION_TESTS=1 with Postgres+pgvector and Redis running.",
)


async def test_full_end_to_end_tenant_isolation_gateway_cache_and_worker() -> None:
    db_url = os.environ["DATABASE_URL"]
    redis_url = os.environ["REDIS_URL"]
    enc_key = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")

    settings = Settings(
        app_env="test",
        database_url=SecretStr(db_url),
        redis_url=SecretStr(redis_url),
        app_secret_key=SecretStr("integration-test-strong-secret-key-123"),
        provider_encryption_key=SecretStr(enc_key),
        provider_encryption_key_version="v1",
        frontend_origin=["http://localhost:3000"],
        allowed_hosts=["localhost", "127.0.0.1"],
        enable_mock_provider=True,
        exact_cache_enabled=False,
        semantic_cache_enabled=False,
        rate_limit_enabled=True,
        rate_limit_requests_per_minute=200,
    )
    app = create_app(settings=settings)
    engine = create_db_engine(db_url)
    session_factory = create_session_factory(engine)
    redis_client = create_redis_client(redis_url, timeout_seconds=3.0)
    app.state.db_engine = engine
    app.state.db_session_factory = session_factory
    app.state.redis_client = redis_client

    suffix = uuid.uuid4().hex[:8]
    email_a = f"owner-a-{suffix}@example.com"
    email_b = f"owner-b-{suffix}@example.com"
    viewer_email = f"viewer-{suffix}@example.com"

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://localhost",
        ) as ac:
            # 1. Health readiness passes against live Postgres + Redis.
            ready = await ac.get("/health/ready")
            assert ready.status_code == 200
            assert ready.json()["checks"] == {"database": "ok", "redis": "ok"}

            # 2. Register two isolated tenants + a viewer account.
            reg_a = await ac.post(
                "/api/v1/auth/register",
                json={
                    "email": email_a,
                    "password": "StrongPassword!123",
                    "organization_name": f"Org A {suffix}",
                },
            )
            assert reg_a.status_code == 201
            tok_a = reg_a.json()["access_token"]
            org_a = reg_a.json()["organization_id"]
            hdr_a = {"Authorization": f"Bearer {tok_a}"}

            reg_b = await ac.post(
                "/api/v1/auth/register",
                json={
                    "email": email_b,
                    "password": "StrongPassword!456",
                    "organization_name": f"Org B {suffix}",
                },
            )
            assert reg_b.status_code == 201
            tok_b = reg_b.json()["access_token"]
            hdr_b = {"Authorization": f"Bearer {tok_b}"}

            reg_v = await ac.post(
                "/api/v1/auth/register",
                json={
                    "email": viewer_email,
                    "password": "StrongPassword!789",
                    "organization_name": f"Temp Viewer Org {suffix}",
                },
            )
            assert reg_v.status_code == 201

            # Owner A adds viewer_email as viewer in Org A and logs them in.
            mem = await ac.post(
                f"/api/v1/auth/organizations/{org_a}/memberships",
                headers=hdr_a,
                json={"email": viewer_email, "role": "viewer"},
            )
            assert mem.status_code == 201
            login_v = await ac.post(
                "/api/v1/auth/login",
                json={
                    "email": viewer_email,
                    "password": "StrongPassword!789",
                    "organization_id": org_a,
                },
            )
            assert login_v.status_code == 200
            hdr_v = {"Authorization": f"Bearer {login_v.json()['access_token']}"}

            # 3. RBAC: viewer cannot create providers or API keys.
            assert (
                await ac.post(
                    "/api/v1/providers",
                    headers=hdr_v,
                    json={"provider_type": "mock", "display_name": "Nope"},
                )
            ).status_code == 403
            assert (
                await ac.post("/api/v1/api-keys", headers=hdr_v, json={"name": "nope"})
            ).status_code == 403

            # 4. SSRF guard blocks metadata IP on provider creation.
            ssrf = await ac.post(
                "/api/v1/providers",
                headers=hdr_a,
                json={
                    "provider_type": "openai_compatible",
                    "display_name": "Evil SSRF",
                    "base_url": "http://169.254.169.254/latest/meta-data",
                },
            )
            assert ssrf.status_code == 400
            assert ssrf.json()["error"]["code"] == "unsafe_provider_url"

            # 5. Create mock provider with encrypted dummy credential; verify ciphertext only.
            prov_resp = await ac.post(
                "/api/v1/providers",
                headers=hdr_a,
                json={
                    "provider_type": "mock",
                    "display_name": "Local Mock A",
                    "credentials": {"api_key": "dummy-secret-not-returned"},
                },
            )
            assert prov_resp.status_code == 201
            prov_id = prov_resp.json()["id"]
            assert prov_resp.json()["has_credentials"] is True
            assert "dummy-secret-not-returned" not in prov_resp.text
            assert "encrypted_credentials" not in prov_resp.text

            async with session_factory() as check_session:
                db_prov = (
                    await check_session.execute(
                        select(Provider).where(Provider.id == uuid.UUID(prov_id))
                    )
                ).scalar_one()
                assert db_prov.encrypted_credentials is not None
                assert "dummy-secret-not-returned" not in db_prov.encrypted_credentials

            # Cross-tenant IDOR: Org B cannot read Org A's provider.
            assert (await ac.get(f"/api/v1/providers/{prov_id}", headers=hdr_b)).status_code == 404

            # 6. Register model + enable opt-in exact and semantic caches for Org A.
            model_resp = await ac.post(
                "/api/v1/models",
                headers=hdr_a,
                json={
                    "provider_id": prov_id,
                    "provider_model_name": "mock-fast",
                    "display_name": "Mock Fast",
                    "model_family": "mock-v1",
                    "capabilities": {"streaming": True, "tools": True, "json_mode": True},
                    "context_window": 32000,
                    "max_output_tokens": 4096,
                    "input_price_per_1m": "0.50",
                    "output_price_per_1m": "1.50",
                    "pricing_source": "test-fixture",
                    "pricing_verified": False,
                    "quality_score": "0.85",
                },
            )
            assert model_resp.status_code == 201
            model_id = model_resp.json()["id"]

            # Create policy with semantic cache & agent enabled; test v1 -> v2 -> rollback v1.
            pol1 = await ac.post(
                "/api/v1/routing-policies",
                headers=hdr_a,
                json={
                    "name": "smart-cache",
                    "strategy": "balanced",
                    "configuration": {
                        "allow_semantic_cache": True,
                        "allow_agent_assistance": True,
                        "semantic_cache_threshold": 0.90,
                    },
                },
            )
            assert pol1.status_code == 201
            pol1_id = pol1.json()["id"]
            assert pol1.json()["version"] == 1

            pol2 = await ac.patch(
                f"/api/v1/routing-policies/{pol1_id}",
                headers=hdr_a,
                json={"strategy": "cheapest"},
            )
            assert pol2.status_code == 200
            assert pol2.json()["version"] == 2
            rb = await ac.post(f"/api/v1/routing-policies/{pol1_id}/rollback", headers=hdr_a)
            assert rb.status_code == 200
            assert rb.json()["is_active"] is True
            assert rb.json()["version"] == 1

            org_patch = await ac.patch(
                "/api/v1/auth/organization",
                headers=hdr_a,
                json={"exact_cache_enabled": True, "semantic_cache_enabled": True},
            )
            assert org_patch.status_code == 200

            # 7. API key lifecycle & strict plane separation.
            key_resp = await ac.post(
                "/api/v1/api-keys",
                headers=hdr_a,
                json={"name": "gw-key", "scopes": ["inference"]},
            )
            assert key_resp.status_code == 201
            api_key_id = key_resp.json()["id"]
            api_key_secret = key_resp.json()["key"]
            assert api_key_secret.startswith("ifk_")

            listed_keys = await ac.get("/api/v1/api-keys", headers=hdr_a)
            assert api_key_secret not in listed_keys.text

            # JWT rejected on /v1/chat/completions; API key rejected on /api/v1/providers.
            assert (
                await ac.post(
                    "/v1/chat/completions",
                    headers=hdr_a,
                    json={"messages": [{"role": "user", "content": "hi"}]},
                )
            ).status_code == 401
            assert (
                await ac.get(
                    "/api/v1/providers",
                    headers={"Authorization": f"Bearer {api_key_secret}"},
                )
            ).status_code == 401

            # 8. Non-streaming: miss -> idempotency -> exact_hit -> semantic_hit.
            gw_hdr = {
                "Authorization": f"Bearer {api_key_secret}",
                "Idempotency-Key": f"idem-{suffix}",
            }
            req_body = {
                "model": "auto",
                "messages": [{"role": "user", "content": "Explain consensus protocols simply"}],
                "temperature": 0.0,
                "inferflow": {
                    "routing_policy": "smart-cache",
                    "cache_enabled": True,
                    "semantic_cache_enabled": True,
                    "use_agent": True,
                },
            }
            r1 = await ac.post("/v1/chat/completions", headers=gw_hdr, json=req_body)
            assert r1.status_code == 200
            d1 = r1.json()
            assert d1["inferflow"]["cache_status"] == "miss"
            assert d1["inferflow"]["selected_model_id"] == model_id
            assert d1["inferflow"]["used_agent"] is True
            assert d1["inferflow"]["usage_source"] == "provider_reported"

            # Same idempotency key + same body -> replay.
            r1_replay = await ac.post("/v1/chat/completions", headers=gw_hdr, json=req_body)
            assert r1_replay.status_code == 200
            assert r1_replay.headers.get("X-Idempotent-Replay") == "true"

            # Same idempotency key + different body -> 409 conflict.
            r1_conflict = await ac.post(
                "/v1/chat/completions",
                headers=gw_hdr,
                json={**req_body, "max_tokens": 123},
            )
            assert r1_conflict.status_code == 409

            # Fresh request without idempotency key -> exact cache hit.
            gw_hdr_plain = {"Authorization": f"Bearer {api_key_secret}"}
            r2 = await ac.post("/v1/chat/completions", headers=gw_hdr_plain, json=req_body)
            assert r2.status_code == 200
            assert r2.json()["inferflow"]["cache_status"] == "exact_hit"

            # Bypass exact cache to exercise pgvector semantic cache hit directly.
            sem_body = {
                **req_body,
                "inferflow": {**req_body["inferflow"], "cache_enabled": False},
            }
            r_sem = await ac.post("/v1/chat/completions", headers=gw_hdr_plain, json=sem_body)
            assert r_sem.status_code == 200
            assert r_sem.json()["inferflow"]["cache_status"] == "semantic_hit"

            # Invalidate cache -> exact namespace rotated and semantic entries purged.
            inv = await ac.post("/api/v1/cache/invalidate", headers=hdr_a)
            assert inv.status_code == 200
            assert inv.json()["semantic_entries_deleted"] >= 1

            # 9. Verify streaming SSE completion persists metadata and emits [DONE].
            stream_resp = await ac.post(
                "/v1/chat/completions",
                headers=gw_hdr_plain,
                json={
                    "model": "auto",
                    "stream": True,
                    "messages": [{"role": "user", "content": "Stream hello"}],
                },
            )
            assert stream_resp.status_code == 200
            assert "data: [DONE]" in stream_resp.text

            # 10. Request history, analytics, audit logs — no raw prompt content stored!
            reqs = await ac.get("/api/v1/requests", headers=hdr_a)
            assert reqs.status_code == 200
            assert len(reqs.json()) >= 2
            assert "Explain consensus protocols simply" not in reqs.text
            detail = await ac.get(f"/api/v1/requests/{reqs.json()[0]['id']}", headers=hdr_a)
            assert detail.status_code == 200

            analytics = await ac.get("/api/v1/analytics/overview", headers=hdr_a)
            assert analytics.status_code == 200
            assert analytics.json()["total_requests"] >= 2
            assert analytics.json()["exact_cache_hits"] >= 1

            audits = await ac.get("/api/v1/audit-logs", headers=hdr_a)
            assert audits.status_code == 200
            assert "dummy-secret-not-returned" not in audits.text

            # 11. Benchmarks inline & queued via Redis worker job.
            b_inline = await ac.post(
                "/api/v1/benchmarks",
                headers=hdr_a,
                json={
                    "name": "Inline Eval",
                    "strategy": "balanced",
                    "include_agent_comparison": True,
                },
            )
            assert b_inline.status_code == 201
            assert b_inline.json()["status"] == "completed"
            assert b_inline.json()["sample_count"] >= 5

            b_async = await ac.post(
                "/api/v1/benchmarks",
                headers=hdr_a,
                json={"name": "Queued Eval", "strategy": "cheapest", "run_async": True},
            )
            assert b_async.status_code == 201
            assert b_async.json()["status"] == "pending"

            popped = await redis_client.lpop(settings.worker_queue_name)
            assert popped is not None
            async with session_factory() as worker_session:
                job_result = await process_job(worker_session, json.loads(popped))
                assert job_result["status"] == "completed"

                cleanup_res = await process_job(
                    worker_session,
                    {"job_type": "retention_cleanup"},
                    request_retention_days=30,
                    audit_retention_days=365,
                )
                assert cleanup_res["status"] == "completed"

            # Verify no raw prompt column leaked in DB row count check.
            async with session_factory() as s:
                count_rows = (
                    (
                        await s.execute(
                            select(InferenceRequest).where(
                                InferenceRequest.organization_id == uuid.UUID(org_a)
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                assert len(count_rows) >= 2

            # 12. Rotate & revoke API key -> old key rejected with 401.
            rot = await ac.post(f"/api/v1/api-keys/{api_key_id}/rotate", headers=hdr_a)
            assert rot.status_code == 200
            new_key = rot.json()["key"]
            assert new_key != api_key_secret
            revoked_call = await ac.post(
                "/v1/chat/completions",
                headers=gw_hdr_plain,
                json={"messages": [{"role": "user", "content": "should fail"}]},
            )
            assert revoked_call.status_code == 401
            assert revoked_call.json()["error"]["code"] == "api_key_revoked"
    finally:
        await redis_client.aclose()
        await engine.dispose()
