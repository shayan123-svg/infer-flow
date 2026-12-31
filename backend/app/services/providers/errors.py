"""Normalized provider error types and HTTP status classification."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import status


@dataclass
class ProviderError(Exception):
    """Provider-neutral error with normalized code, HTTP status, and retryability."""

    code: str
    message: str
    status_code: int = status.HTTP_502_BAD_GATEWAY
    retryable: bool = False
    provider_request_id: str | None = None

    def __str__(self) -> str:
        return self.message


def classify_http_status(
    status_code: int,
    *,
    provider_request_id: str | None = None,
) -> ProviderError:
    """Map an upstream HTTP error status to a safe normalized ProviderError without raw bodies."""
    if status_code in {401, 403}:
        return ProviderError(
            code="provider_auth_failed",
            message="Upstream provider rejected the configured credentials.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            retryable=False,
            provider_request_id=provider_request_id,
        )
    if status_code == 404:
        return ProviderError(
            code="provider_model_not_found",
            message="Requested model was not found on the upstream provider.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            retryable=False,
            provider_request_id=provider_request_id,
        )
    if status_code == 408 or status_code == 504:
        return ProviderError(
            code="provider_timeout",
            message="The selected provider did not respond within the configured timeout.",
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            retryable=True,
            provider_request_id=provider_request_id,
        )
    if status_code == 429:
        return ProviderError(
            code="provider_rate_limited",
            message="The selected provider rate limited this request.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            retryable=True,
            provider_request_id=provider_request_id,
        )
    if 400 <= status_code < 500:
        return ProviderError(
            code="provider_bad_request",
            message="The upstream provider rejected the request parameters.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            retryable=False,
            provider_request_id=provider_request_id,
        )
    if status_code >= 500:
        return ProviderError(
            code="provider_unavailable",
            message="The upstream provider is temporarily unavailable.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            retryable=True,
            provider_request_id=provider_request_id,
        )
    return ProviderError(
        code="provider_error",
        message="The upstream provider returned an unexpected error.",
        status_code=status.HTTP_502_BAD_GATEWAY,
        retryable=False,
        provider_request_id=provider_request_id,
    )
