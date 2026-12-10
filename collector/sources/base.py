from __future__ import annotations

import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Callable

import httpx

from services.http_retry import HttpRequestError, request_with_retry


class SourceError(RuntimeError):
    """Base error for source fetch or schema failures."""


class SourceFetchError(SourceError):
    """Raised when a source cannot be fetched over HTTP."""


class SourceSchemaError(SourceError):
    """Raised when a source returns non-JSON or an unexpected schema."""


@dataclass(frozen=True)
class SourceFetchResult:
    """Output of fetching and extracting raw records from a single source."""

    source_id: str
    raw_records: list[dict[str, Any]]
    duration_ms: float
    raw_payload: Any = None


class BaseSource(ABC):
    """Base adapter for external market price sources."""

    source_id: str

    def __init__(
        self,
        url: str,
        *,
        timeout_seconds: float = 10.0,
        max_attempts: int = 3,
        backoff_base_seconds: float = 1.0,
        max_retry_after_seconds: float = 60.0,
        client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        logger: logging.Logger | None = None,
    ) -> None:
        self.url = url
        self.timeout_seconds = timeout_seconds
        self.max_attempts = max_attempts
        self.backoff_base_seconds = backoff_base_seconds
        self.max_retry_after_seconds = max_retry_after_seconds
        self._client = client
        self._sleep_fn = sleep_fn
        self.logger = logger or logging.getLogger(f"collector.sources.{self.source_id}")

    @abstractmethod
    def parse_payload(self, payload: Any) -> list[dict[str, Any]]:
        """Extract raw price record dicts from the decoded JSON payload."""

    def fetch(self) -> SourceFetchResult:
        started = time.monotonic()
        owns_client = self._client is None
        client = self._client or httpx.Client(timeout=self.timeout_seconds, follow_redirects=True)
        try:
            try:
                response = request_with_retry(
                    client,
                    "GET",
                    self.url,
                    max_attempts=self.max_attempts,
                    backoff_base_seconds=self.backoff_base_seconds,
                    max_retry_after_seconds=self.max_retry_after_seconds,
                    sleep_fn=self._sleep_fn,
                    logger=self.logger,
                    operation_name=f"fetch:{self.source_id}",
                    headers={"User-Agent": "GoldMonitorCollector/1.0", "Accept": "application/json"},
                )
            except HttpRequestError as exc:
                raise SourceFetchError(str(exc)) from exc

            try:
                payload = response.json()
            except (json.JSONDecodeError, ValueError) as exc:
                raise SourceSchemaError(
                    f"{self.source_id} returned invalid JSON: {exc}"
                ) from exc

            raw_records = self.parse_payload(payload)
        finally:
            if owns_client:
                client.close()

        duration_ms = round((time.monotonic() - started) * 1000.0, 2)
        return SourceFetchResult(
            source_id=self.source_id,
            raw_records=raw_records,
            duration_ms=duration_ms,
            raw_payload=payload,
        )
