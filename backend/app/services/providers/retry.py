"""Bounded exponential backoff retry runner with jitter and timeout enforcement."""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable

from fastapi import status

from app.services.providers.errors import ProviderError


async def run_with_retry_and_timeout[T](
    operation: Callable[[], Awaitable[T]],
    *,
    timeout_seconds: float,
    max_retries: int = 2,
    base_delay_seconds: float = 0.25,
    max_delay_seconds: float = 4.0,
    on_attempt_failure: Callable[[int, ProviderError], Awaitable[None]] | None = None,
) -> tuple[T, int]:
    """Execute an async provider call with bounded timeout and retryable-only backoff.

    Returns (result, total_attempts). Never retries non-retryable ProviderErrors or cancellations.
    """
    attempts = 0
    max_attempts = 1 + max(0, max_retries)
    last_error: ProviderError | None = None

    while attempts < max_attempts:
        attempts += 1
        try:
            result = await asyncio.wait_for(operation(), timeout=timeout_seconds)
            return result, attempts
        except TimeoutError:
            last_error = ProviderError(
                code="provider_timeout",
                message="The selected provider did not respond within the configured timeout.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                retryable=True,
            )
        except ProviderError as exc:
            last_error = exc
        except asyncio.CancelledError:
            raise

        if on_attempt_failure is not None:
            await on_attempt_failure(attempts, last_error)

        if not last_error.retryable or attempts >= max_attempts:
            raise last_error

        exp_delay = min(max_delay_seconds, base_delay_seconds * (2 ** (attempts - 1)))
        jitter = random.uniform(0.0, exp_delay * 0.25) if exp_delay > 0 else 0.0
        if exp_delay + jitter > 0:
            await asyncio.sleep(exp_delay + jitter)

    assert last_error is not None
    raise last_error
