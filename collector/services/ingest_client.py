from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Callable

import httpx

from schemas.price_record import IngestBatch
from services.http_retry import HttpRequestError, request_with_retry


class IngestError(RuntimeError):
    """Raised when sending a normalized batch to Backend fails."""


@dataclass(frozen=True)
class IngestResult:
    """Outcome of posting a single batch to POST /api/v1/internal/prices."""

    batch_id: str
    sent_count: int
    status_code: int
    duration_ms: float
    response_body: Any = None


class IngestClient:
    """HTTP client for POST /api/v1/internal/prices with X-API-Key auth and bounded retries."""

    def __init__(
        self,
        ingest_url: str,
        internal_api_token: str,
        *,
        timeout_seconds: float = 10.0,
        max_attempts: int = 3,
        backoff_base_seconds: float = 1.0,
        max_retry_after_seconds: float = 60.0,
        client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        logger: logging.Logger | None = None,
    ) -> None:
        self.ingest_url = ingest_url
        self.internal_api_token = internal_api_token
        self.timeout_seconds = timeout_seconds
        self.max_attempts = max_attempts
        self.backoff_base_seconds = backoff_base_seconds
        self.max_retry_after_seconds = max_retry_after_seconds
        self._client = client
        self._sleep_fn = sleep_fn
        self.logger = logger or logging.getLogger("collector.ingest")

    def send_batch(self, batch: IngestBatch) -> IngestResult:
        if not batch.items:
            raise ValueError("Cannot send an empty IngestBatch")
        if not self.internal_api_token:
            raise IngestError(
                "INTERNAL_API_KEY / INTERNAL_API_TOKEN is missing; refusing unauthenticated ingest"
            )

        # Serialize once so retries transmit the exact same batch_id and body.
        payload_bytes = json.dumps(batch.to_dict(), ensure_ascii=False).encode("utf-8")
        headers = {
            "X-API-Key": self.internal_api_token,
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": "GoldMonitorCollector/1.0",
        }

        started = time.monotonic()
        owns_client = self._client is None
        client = self._client or httpx.Client(timeout=self.timeout_seconds)
        try:
            try:
                response = request_with_retry(
                    client,
                    "POST",
                    self.ingest_url,
                    max_attempts=self.max_attempts,
                    backoff_base_seconds=self.backoff_base_seconds,
                    max_retry_after_seconds=self.max_retry_after_seconds,
                    sleep_fn=self._sleep_fn,
                    logger=self.logger,
                    operation_name=f"ingest:{batch.batch_id}",
                    headers=headers,
                    content=payload_bytes,
                )
            except HttpRequestError as exc:
                raise IngestError(str(exc)) from exc

            try:
                response_body = response.json() if response.content else None
            except ValueError:
                response_body = response.text[:200] if response.text else None
        finally:
            if owns_client:
                client.close()

        duration_ms = round((time.monotonic() - started) * 1000.0, 2)
        if isinstance(response_body, dict):
            accepted = response_body.get("accepted")
            duplicate = response_body.get("duplicate")
            rejected = response_body.get("rejected")
            self.logger.info(
                "Ingested batch_id=%s sent=%d accepted=%s duplicate=%s backend_rejected=%s status=%d duration_ms=%.2f",
                batch.batch_id,
                len(batch.items),
                accepted,
                duplicate,
                rejected,
                response.status_code,
                duration_ms,
            )
            if isinstance(rejected, int) and rejected > 0:
                self.logger.warning(
                    "Backend rejected %d item(s) in batch_id=%s",
                    rejected,
                    batch.batch_id,
                )
        else:
            self.logger.info(
                "Ingested batch_id=%s sent=%d status=%d duration_ms=%.2f",
                batch.batch_id,
                len(batch.items),
                response.status_code,
                duration_ms,
            )
        return IngestResult(
            batch_id=batch.batch_id,
            sent_count=len(batch.items),
            status_code=response.status_code,
            duration_ms=duration_ms,
            response_body=response_body,
        )
