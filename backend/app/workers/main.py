"""Standalone async worker process entrypoint: python -m app.workers.main."""

from __future__ import annotations

import asyncio
import json
import logging
import signal

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.redis import create_redis_client
from app.database.session import create_db_engine, create_session_factory
from app.workers.tasks import process_job

logger = logging.getLogger(__name__)


async def run_worker_loop() -> None:
    settings = get_settings()
    configure_logging(log_level=settings.log_level, environment=settings.app_env)

    engine = create_db_engine(
        settings.database_url.get_secret_value(),
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        ssl_mode=settings.database_ssl_mode,
        statement_cache_size=settings.database_statement_cache_size,
    )
    session_factory = create_session_factory(engine)
    redis_client = create_redis_client(
        settings.redis_url.get_secret_value(),
        timeout_seconds=max(
            settings.health_check_timeout_seconds, settings.worker_poll_timeout_seconds + 2.0
        ),
    )

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop_event.set)

    logger.info("InferFlow worker started", extra={"queue": settings.worker_queue_name})
    try:
        while not stop_event.is_set():
            try:
                item = await redis_client.blpop(
                    [settings.worker_queue_name],
                    timeout=settings.worker_poll_timeout_seconds,
                )
            except Exception as exc:
                logger.warning(
                    "Worker queue poll failed",
                    extra={"error_type": type(exc).__name__},
                )
                await asyncio.sleep(1.0)
                continue

            if item is None:
                continue
            _, raw_payload = item
            try:
                job = json.loads(raw_payload)
                if not isinstance(job, dict):
                    raise ValueError("Worker job payload must be a JSON object.")
                async with session_factory() as session:
                    result = await process_job(
                        session,
                        job,
                        request_retention_days=settings.retention_request_days,
                        audit_retention_days=settings.retention_audit_days,
                    )
                logger.info("Worker job completed", extra={"result": result})
            except Exception as exc:
                logger.exception(
                    "Worker job failed",
                    extra={"error_type": type(exc).__name__},
                )
    finally:
        await redis_client.aclose()
        await engine.dispose()
        logger.info("InferFlow worker stopped")


def main() -> None:
    asyncio.run(run_worker_loop())


if __name__ == "__main__":
    main()
