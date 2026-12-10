from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from schemas.price_record import (
    PriceRecord,
    PriceValidationError,
    QuarantinedRecord,
    format_utc_iso8601,
)


@dataclass(frozen=True)
class NormalizeResult:
    """Result of validating and normalizing a list of raw records."""

    valid_records: list[PriceRecord]
    quarantined_records: list[QuarantinedRecord]
    fetched_count: int
    normalized_count: int
    rejected_count: int
    max_latency_seconds: float | None
    quarantine_file: Path | None = None


def _iso_to_utc_datetime(iso_str: str) -> datetime:
    text = iso_str[:-1] + "+00:00" if iso_str.endswith("Z") else iso_str
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def _persist_quarantine(
    records: list[QuarantinedRecord],
    quarantine_dir: Path,
    now_utc: datetime,
    logger: logging.Logger,
) -> Path | None:
    if not records:
        return None
    try:
        quarantine_dir.mkdir(parents=True, exist_ok=True)
        file_path = quarantine_dir / f"quarantine_{now_utc.strftime('%Y%m%d')}.jsonl"
        with file_path.open("a", encoding="utf-8", newline="\n") as fh:
            for item in records:
                fh.write(json.dumps(item.to_dict(), ensure_ascii=False) + "\n")
        return file_path
    except OSError as exc:
        logger.warning("Failed to write quarantine file in %s: %s", quarantine_dir, exc)
        return None


class NormalizeService:
    """Validates raw records, formats canonical fields, and quarantines invalid rows."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger or logging.getLogger("collector.normalize")

    def normalize(
        self,
        raw_records: Iterable[dict[str, Any]],
        *,
        collected_at: str,
        force_source: str | None = None,
        quarantine_dir: Path | None = None,
    ) -> NormalizeResult:
        raw_list = list(raw_records)
        valid_records: list[PriceRecord] = []
        quarantined_records: list[QuarantinedRecord] = []
        latencies: list[float] = []

        now_utc = datetime.now(timezone.utc)
        quarantined_at = format_utc_iso8601(now_utc)

        for raw in raw_list:
            raw_source = (
                force_source
                if force_source is not None
                else str(raw.get("source") if isinstance(raw, dict) else "unknown")
            )
            try:
                record = PriceRecord.from_raw(
                    raw,
                    collected_at=collected_at,
                    force_source=force_source,
                )
                valid_records.append(record)
                observed_dt = _iso_to_utc_datetime(record.observed_at)
                collected_dt = _iso_to_utc_datetime(record.collected_at)
                latencies.append(round((collected_dt - observed_dt).total_seconds(), 2))
            except PriceValidationError as exc:
                self.logger.warning(
                    "Quarantined invalid record source=%s item=%s reason=%s detail=%s",
                    raw_source,
                    raw.get("item_code") if isinstance(raw, dict) else None,
                    exc.reason,
                    exc.detail,
                )
                quarantined_records.append(
                    QuarantinedRecord(
                        source=raw_source or "unknown",
                        reason=exc.reason,
                        detail=exc.detail,
                        raw_record=raw,
                        quarantined_at=quarantined_at,
                    )
                )

        quarantine_file: Path | None = None
        if quarantine_dir is not None and quarantined_records:
            quarantine_file = _persist_quarantine(
                quarantined_records, quarantine_dir, now_utc, self.logger
            )

        max_latency = max(latencies) if latencies else None
        return NormalizeResult(
            valid_records=valid_records,
            quarantined_records=quarantined_records,
            fetched_count=len(raw_list),
            normalized_count=len(valid_records),
            rejected_count=len(quarantined_records),
            max_latency_seconds=max_latency,
            quarantine_file=quarantine_file,
        )
