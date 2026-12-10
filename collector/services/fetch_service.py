from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Sequence

import httpx

from config import CollectorConfig
from schemas.price_record import format_utc_iso8601
from sources.base import BaseSource, SourceError
from sources.gold_api import GoldApiSource
from sources.vang_today import VangTodaySource


@dataclass(frozen=True)
class SourceOutcome:
    """Per-source execution status during a fetch cycle."""

    source_id: str
    ok: bool
    fetched_count: int
    duration_ms: float
    error: str | None = None


@dataclass(frozen=True)
class FetchCycleResult:
    """Aggregated raw fetch output across all enabled sources."""

    collected_at: str
    outcomes: list[SourceOutcome]
    raw_records: list[dict[str, Any]]

    @property
    def failed_sources(self) -> list[SourceOutcome]:
        return [outcome for outcome in self.outcomes if not outcome.ok]

    @property
    def succeeded_sources(self) -> list[SourceOutcome]:
        return [outcome for outcome in self.outcomes if outcome.ok]


def build_sources(
    config: CollectorConfig,
    *,
    clients: dict[str, httpx.Client] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> list[BaseSource]:
    """Instantiate configured source adapters."""
    client_map = clients or {}
    common_kwargs = {
        "timeout_seconds": config.request_timeout_seconds,
        "max_attempts": config.max_attempts,
        "backoff_base_seconds": config.backoff_base_seconds,
        "max_retry_after_seconds": config.max_retry_after_seconds,
        "sleep_fn": sleep_fn,
    }

    sources: list[BaseSource] = []
    for name in config.enabled_sources:
        key = name.strip().lower()
        if key in ("vang_today", "vang-today"):
            sources.append(
                VangTodaySource(
                    config.vang_today_url,
                    client=client_map.get("vang_today") or client_map.get("vang-today"),
                    **common_kwargs,
                )
            )
        elif key in ("gold_api", "gold-api"):
            sources.append(
                GoldApiSource(
                    config.gold_api_url,
                    client=client_map.get("gold_api") or client_map.get("gold-api"),
                    **common_kwargs,
                )
            )
        else:
            raise ValueError(f"Unsupported collector source: {name!r}")
    return sources


class FetchService:
    """Fetches raw market records independently from each configured source."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger or logging.getLogger("collector.fetch")

    def fetch_all(
        self,
        sources: Sequence[BaseSource],
        *,
        now_fn: Callable[[], datetime] | None = None,
    ) -> FetchCycleResult:
        if not sources:
            raise ValueError("At least one source adapter must be configured")

        clock = now_fn or (lambda: datetime.now(timezone.utc))
        collected_at = format_utc_iso8601(clock())

        outcomes: list[SourceOutcome] = []
        raw_records: list[dict[str, Any]] = []

        for source in sources:
            started = time.monotonic()
            try:
                result = source.fetch()
                raw_records.extend(result.raw_records)
                outcomes.append(
                    SourceOutcome(
                        source_id=source.source_id,
                        ok=True,
                        fetched_count=len(result.raw_records),
                        duration_ms=result.duration_ms,
                    )
                )
                self.logger.info(
                    "Fetched source=%s count=%d duration_ms=%.2f",
                    source.source_id,
                    len(result.raw_records),
                    result.duration_ms,
                )
            except SourceError as exc:
                duration_ms = round((time.monotonic() - started) * 1000.0, 2)
                outcomes.append(
                    SourceOutcome(
                        source_id=source.source_id,
                        ok=False,
                        fetched_count=0,
                        duration_ms=duration_ms,
                        error=str(exc),
                    )
                )
                self.logger.error(
                    "Source failed source=%s duration_ms=%.2f error=%s",
                    source.source_id,
                    duration_ms,
                    exc,
                )

        return FetchCycleResult(
            collected_at=collected_at,
            outcomes=outcomes,
            raw_records=raw_records,
        )
