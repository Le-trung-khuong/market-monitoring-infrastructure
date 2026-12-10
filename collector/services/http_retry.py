from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Callable

import httpx


class HttpRequestError(RuntimeError):
    """Base error raised when an HTTP request fails."""


class HttpClientError(HttpRequestError):
    """Non-retryable HTTP 4xx client error (excluding 429)."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        super().__init__(message)


class HttpServerError(HttpRequestError):
    """Retryable HTTP 5xx server error after exhausting attempts."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        super().__init__(message)


class HttpRateLimitError(HttpRequestError):
    """HTTP 429 rate-limit error when retries are exhausted or Retry-After too large."""

    def __init__(self, message: str, retry_after_seconds: float | None = None) -> None:
        self.retry_after_seconds = retry_after_seconds
        super().__init__(message)


class HttpTransportExhaustedError(HttpRequestError):
    """Network or timeout error after exhausting bounded retries."""


def parse_retry_after(
    header_value: str | None,
    *,
    now: datetime | None = None,
) -> float | None:
    """Parse HTTP Retry-After header (seconds or HTTP-date) into delay seconds."""
    if header_value is None:
        return None
    text = header_value.strip()
    if not text:
        return None

    try:
        seconds = float(text)
        return max(0.0, seconds)
    except ValueError:
        pass

    try:
        target_dt = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None

    if target_dt.tzinfo is None:
        target_dt = target_dt.replace(tzinfo=timezone.utc)
    ref_dt = now if now is not None else datetime.now(timezone.utc)
    return max(0.0, (target_dt - ref_dt).total_seconds())


def request_with_retry(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    max_attempts: int = 3,
    backoff_base_seconds: float = 1.0,
    max_retry_after_seconds: float = 60.0,
    sleep_fn: Callable[[float], None] = time.sleep,
    logger: logging.Logger | None = None,
    operation_name: str = "http_request",
    **request_kwargs: Any,
) -> httpx.Response:
    """Execute an HTTP request with bounded retries for network/5xx/429 errors."""
    if max_attempts < 1:
        raise ValueError(f"max_attempts must be >= 1, got {max_attempts}")

    log = logger or logging.getLogger("collector.http")

    for attempt in range(1, max_attempts + 1):
        try:
            response = client.request(method, url, **request_kwargs)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            if attempt >= max_attempts:
                raise HttpTransportExhaustedError(
                    f"{operation_name} failed after {attempt} attempt(s): {type(exc).__name__}: {exc}"
                ) from exc
            delay = backoff_base_seconds * (2 ** (attempt - 1))
            log.warning(
                "%s transient error (%s), retrying in %.2fs (attempt %d/%d)",
                operation_name,
                type(exc).__name__,
                delay,
                attempt,
                max_attempts,
            )
            sleep_fn(delay)
            continue

        status = response.status_code
        if 200 <= status < 300:
            return response

        if status == 429:
            retry_after = parse_retry_after(response.headers.get("Retry-After"))
            if retry_after is not None and retry_after > max_retry_after_seconds:
                raise HttpRateLimitError(
                    f"{operation_name} rate limited (HTTP 429): Retry-After={retry_after:.1f}s "
                    f"exceeds max_retry_after_seconds={max_retry_after_seconds:.1f}s",
                    retry_after_seconds=retry_after,
                )
            if attempt >= max_attempts:
                raise HttpRateLimitError(
                    f"{operation_name} rate limited (HTTP 429) after {attempt} attempt(s)",
                    retry_after_seconds=retry_after,
                )
            delay = (
                retry_after
                if retry_after is not None
                else backoff_base_seconds * (2 ** (attempt - 1))
            )
            log.warning(
                "%s rate limited (HTTP 429), sleeping %.2fs before retry (attempt %d/%d)",
                operation_name,
                delay,
                attempt,
                max_attempts,
            )
            sleep_fn(delay)
            continue

        if 500 <= status < 600:
            snippet = response.text[:200].replace("\n", " ").strip()
            if attempt >= max_attempts:
                raise HttpServerError(
                    status,
                    f"{operation_name} returned HTTP {status} after {attempt} attempt(s): {snippet}",
                )
            delay = backoff_base_seconds * (2 ** (attempt - 1))
            log.warning(
                "%s HTTP %d, retrying in %.2fs (attempt %d/%d)",
                operation_name,
                status,
                delay,
                attempt,
                max_attempts,
            )
            sleep_fn(delay)
            continue

        # Non-429 4xx and unexpected non-2xx statuses are not retried.
        snippet = response.text[:200].replace("\n", " ").strip()
        raise HttpClientError(
            status,
            f"{operation_name} failed with non-retryable HTTP {status}: {snippet}",
        )

    raise HttpRequestError(f"{operation_name} terminated unexpectedly")
